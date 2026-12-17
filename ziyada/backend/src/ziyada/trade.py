"""Bids, close, cascade, deposits and orders. The lot row is the single writer."""

from __future__ import annotations

import time
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .domain.auction import Bid as EngineBid
from .domain.auction import LotBook, Proxy, close_outcome, ladder, place
from .domain.fees import build_price
from .domain.money import DomainError, money
from .models import (
    Award,
    AwardLadder,
    Bid,
    Bidder,
    Invoice,
    Lot,
    LotHandle,
    LotTermsAcceptance,
    Order,
    OrderGate,
    ProxyMax,
    Vehicle,
    new_id,
)
from .support import (
    aware,
    broadcast,
    commitment_on,
    exposure_of,
    hours,
    notify,
    now,
    post_ledger,
    refresh_account,
    release_lock,
    security_balance,
    set_lock,
)

_RATES: dict[str, list[float]] = {}
_BOT_NEXT: dict[str, float] = {}
GATES = ("DEPOSIT", "BALANCE", "FINANCE", "INSURANCE", "PDI", "REGISTRATION", "HANDOVER")


def _book(session: Session, lot: Lot) -> LotBook:
    handles = {
        row.bidder_id: row.handle for row in session.query(LotHandle).filter_by(lot_id=lot.id)
    }
    proxies = {
        row.bidder_id: Proxy(row.bidder_id, row.max_halalas, aware(row.commit_ts))
        for row in session.query(ProxyMax).filter_by(lot_id=lot.id)
    }
    book = LotBook(
        minimum_bid=lot.minimum_bid,
        reserve=lot.reserve_halalas,
        price=lot.price,
        leader=lot.leader_bidder_id,
        leader_max=lot.leader_max,
        leader_commit=aware(lot.leader_commit),
        end_at=aware(lot.end_at),
        hard_close_at=aware(lot.hard_close_at),
        scheduled_end_at=aware(lot.scheduled_end_at),
        state=lot.state,
        extension_count=lot.extension_count,
        soft_window=timedelta(seconds=lot.soft_window_s),
        extension=timedelta(seconds=lot.extension_s),
        last_seq=lot.last_seq,
        last_hash=lot.last_hash,
        terms_hash=lot.terms_hash or "genesis",
        format=lot.format,
    )
    book.handles = handles
    book.next_handle = lot.next_handle
    book.proxies = proxies
    return book


def _persist_book(session: Session, lot: Lot, book: LotBook, new_rows: list[EngineBid], source: str, intent: str) -> None:
    for row in new_rows:
        session.add(
            Bid(
                lot_id=lot.id,
                seq=row.seq,
                bidder_id=row.bidder_id,
                handle=row.handle,
                amount=row.amount,
                kind=row.kind,
                commit_ts=row.commit_ts,
                server_ts=row.server_ts,
                request_id=row.request_id,
                source=source,
                payment_intent=intent,
                prev_hash=row.prev_hash,
                hash=row.hash,
            )
        )
        if row.bidder_id not in {
            existing.bidder_id for existing in session.query(LotHandle).filter_by(lot_id=lot.id)
        }:
            session.add(LotHandle(lot_id=lot.id, bidder_id=row.bidder_id, handle=row.handle))
    lot.price = book.price
    lot.leader_bidder_id = book.leader
    lot.leader_max = book.leader_max
    lot.leader_commit = book.leader_commit
    lot.last_seq = book.last_seq
    lot.last_hash = book.last_hash
    lot.next_handle = book.next_handle
    lot.end_at = book.end_at
    lot.extension_count = book.extension_count
    lot.state = book.state
    lot.bid_count = lot.last_seq
    lot.unique_bidders = book.next_handle - 1
    for bidder_id, proxy in book.proxies.items():
        row = session.query(ProxyMax).filter_by(lot_id=lot.id, bidder_id=bidder_id).one_or_none()
        status = "ACTIVE" if bidder_id == book.leader and proxy.max_halalas > book.price else "EXHAUSTED"
        if bidder_id == book.leader and proxy.max_halalas >= book.price:
            status = "ACTIVE" if proxy.max_halalas > book.price else "EXHAUSTED"
        if row is None:
            session.add(
                ProxyMax(
                    lot_id=lot.id,
                    bidder_id=bidder_id,
                    max_halalas=proxy.max_halalas,
                    commit_ts=proxy.commit_ts,
                    status=status,
                )
            )
        else:
            row.max_halalas = proxy.max_halalas
            row.commit_ts = proxy.commit_ts
            row.status = status
    session.flush()


def _rate_limit(bidder_id: str, lot_id: str, source: str) -> None:
    if source == "BOT_DEMO":
        return
    stamp = time.monotonic()
    lot_key = f"{bidder_id}:{lot_id}"
    acc_key = f"{bidder_id}:*"
    for key, window, limit in ((lot_key, 10, 5), (acc_key, 60, 30)):
        hits = [item for item in _RATES.get(key, []) if stamp - item < window]
        if len(hits) >= limit:
            raise DomainError("RATE_LIMITED", 429)
        hits.append(stamp)
        _RATES[key] = hits


def _sync_locks(session: Session, lot: Lot, previous_leader: str | None) -> None:
    if previous_leader and previous_leader != lot.leader_bidder_id:
        release_lock(session, lot.id, previous_leader)
        bidder = session.get(Bidder, previous_leader)
        if bidder:
            refresh_account(session, bidder)
    if lot.leader_bidder_id and lot.state in {"OPEN", "CLOSING"}:
        set_lock(session, lot.id, lot.leader_bidder_id, lot.security_required)
        bidder = session.get(Bidder, lot.leader_bidder_id)
        if bidder:
            refresh_account(session, bidder)


def place_bid(
    session: Session,
    bidder: Bidder,
    lot: Lot,
    kind: str,
    amount: int,
    *,
    request_id: str,
    confirm_large_jump: bool = False,
    accept_terms: bool = False,
    source: str = "WEB",
) -> dict:
    refresh_account(session, bidder)
    if bidder.status != "QUALIFIED":
        code = {
            "SUSPENDED": "BIDDER_SUSPENDED",
            "BLOCKED": "BIDDER_BLOCKED",
            "REGISTERED": "NOT_QUALIFIED",
            "VERIFIED": "NOT_QUALIFIED",
        }.get(bidder.status, "NOT_QUALIFIED")
        raise DomainError(code, 403)
    if bidder.suspended_until and aware(bidder.suspended_until) and aware(bidder.suspended_until) > now():
        raise DomainError("BIDDER_SUSPENDED", 403)
    audience = {"RETAIL": "RETAIL", "CORPORATE": "CORPORATE"}.get(bidder.type, "RETAIL")
    if lot.audience not in {audience, "BOTH"}:
        raise DomainError("AUDIENCE_MISMATCH", 403)
    if lot.state not in {"OPEN", "CLOSING"}:
        raise DomainError("LOT_NOT_OPEN", 409)
    accepted = session.get(LotTermsAcceptance, {"lot_id": lot.id, "bidder_id": bidder.id})
    if accepted is None:
        if not accept_terms:
            raise DomainError("LOT_TERMS_NOT_ACCEPTED", 422)
        session.add(LotTermsAcceptance(lot_id=lot.id, bidder_id=bidder.id, version="v1"))
    account = refresh_account(session, bidder)
    already_locked = commitment_on(session, bidder.id, lot) > 0 and lot.leader_bidder_id == bidder.id
    if not already_locked and account.security_balance - account.locked < lot.security_required:
        raise DomainError("INSUFFICIENT_SECURITY", 422)
    current = commitment_on(session, bidder.id, lot)
    projected = exposure_of(session, bidder.id) - current + amount
    if projected > account.limit_halalas:
        raise DomainError(
            "LIMIT_EXCEEDED",
            422,
            headroom=max(0, account.limit_halalas - (exposure_of(session, bidder.id) - current)),
        )
    if bidder.payment_intent == "FINANCE":
        from .models import Preapproval

        approval = (
            session.query(Preapproval)
            .filter_by(bidder_id=bidder.id, status="APPROVED")
            .order_by(Preapproval.created_at.desc())
            .first()
        )
        if approval is None or amount > approval.amount:
            raise DomainError("FINANCE_CAP_EXCEEDED", 422)
    _rate_limit(bidder.id, lot.id, source)
    previous_leader = lot.leader_bidder_id
    if lot.format == "SEALED":
        return _place_sealed(session, bidder, lot, amount, request_id, source)
    book = _book(session, lot)
    result = place(
        book,
        bidder.id,
        kind,
        amount,
        now(),
        request_id,
        confirm_large_jump=confirm_large_jump,
    )
    _persist_book(session, lot, book, result["newBids"], source, bidder.payment_intent)
    _sync_locks(session, lot, previous_leader)
    if previous_leader and previous_leader != lot.leader_bidder_id:
        notify(
            session,
            "bidder",
            previous_leader,
            "outbid",
            "تم تجاوز عرضك",
            "You were outbid",
            f"السعر الحالي {lot.price // 100:,} ر.س على {lot.code}",
            f"Current price SAR {lot.price // 100:,} on {lot.code}",
            f"/lots/{lot.code}",
        )
    _push_lot(session, lot, result)
    return {
        "bidId": result["newBids"][-1].seq if result["newBids"] else lot.last_seq,
        "seq": lot.last_seq,
        "acceptedAmount": money(result["newBids"][-1].amount if result["newBids"] else lot.price),
        "leading": result["leading"],
        "currentPrice": money(lot.price),
        "minNext": money(result["minNext"]),
        "endAt": aware(lot.end_at).isoformat() if lot.end_at else None,
        "serverTime": now().isoformat(),
        "reserveStatus": result["reserveStatus"],
        "extended": result["extended"],
    }


def _place_sealed(session: Session, bidder: Bidder, lot: Lot, amount: int, request_id: str, source: str) -> dict:
    if amount < lot.minimum_bid:
        raise DomainError("BELOW_MINIMUM", 422, minNext=lot.minimum_bid)
    previous = (
        session.query(Bid)
        .filter_by(lot_id=lot.id, bidder_id=bidder.id, kind="SEALED")
        .order_by(Bid.seq.desc())
        .first()
    )
    if previous and amount <= previous.amount:
        raise DomainError("PROXY_NOT_RAISED", 422)
    stamp = now()
    lot.last_seq += 1
    prev = lot.last_hash or lot.terms_hash or "genesis"
    payload = f"{prev}|{lot.last_seq}|{bidder.id}|{amount}|SEALED|{stamp.isoformat()}|{stamp.isoformat()}"
    digest = __import__("hashlib").sha256(payload.encode()).hexdigest()
    handle = session.get(LotHandle, {"lot_id": lot.id, "bidder_id": bidder.id})
    if handle is None:
        number = lot.next_handle
        lot.next_handle += 1
        session.add(LotHandle(lot_id=lot.id, bidder_id=bidder.id, handle=number))
    else:
        number = handle.handle
    session.add(
        Bid(
            lot_id=lot.id,
            seq=lot.last_seq,
            bidder_id=bidder.id,
            handle=number,
            amount=amount,
            kind="SEALED",
            commit_ts=stamp,
            server_ts=stamp,
            request_id=request_id,
            source=source,
            payment_intent=bidder.payment_intent,
            prev_hash=prev,
            hash=digest,
        )
    )
    lot.last_hash = digest
    lot.bid_count += 1
    set_lock(session, lot.id, bidder.id, lot.security_required)
    refresh_account(session, bidder)
    session.flush()
    return {
        "bidId": lot.last_seq,
        "seq": lot.last_seq,
        "acceptedAmount": money(amount),
        "leading": False,
        "currentPrice": None,
        "minNext": money(lot.minimum_bid),
        "endAt": aware(lot.end_at).isoformat() if lot.end_at else None,
        "serverTime": stamp.isoformat(),
        "reserveStatus": "NO_RESERVE" if lot.reserve_halalas is None else "RESERVE_NOT_MET",
        "extended": False,
        "sealed": True,
    }


def _push_lot(session: Session, lot: Lot, result: dict) -> None:
    history = [
        {
            "handle": row.handle,
            "amount": money(row.amount),
            "kind": row.kind,
            "serverTs": row.server_ts.isoformat(),
        }
        for row in result.get("newBids", [])
    ]
    leader_handle = None
    if lot.leader_bidder_id:
        handle = session.get(LotHandle, {"lot_id": lot.id, "bidder_id": lot.leader_bidder_id})
        leader_handle = handle.handle if handle else None
    payload = {
        "type": "extended" if result.get("extended") else "bid",
        "channel": f"lot:{lot.id}",
        "seq": lot.last_seq,
        "currentPrice": money(lot.price),
        "minNext": money(result["minNext"]),
        "leaderHandle": leader_handle,
        "bidCount": lot.bid_count,
        "reserveStatus": result["reserveStatus"],
        "endAt": aware(lot.end_at).isoformat() if lot.end_at else None,
        "extensionCount": lot.extension_count,
        "history": history,
        "state": lot.state,
    }
    broadcast(session, f"lot:{lot.id}", payload)
    broadcast(session, "ops:lots", {"type": "state", "lotId": lot.id, "code": lot.code, "state": lot.state, "seq": lot.last_seq})


def public_history(session: Session, lot: Lot, limit: int = 50) -> list[dict]:
    rows = session.query(Bid).filter_by(lot_id=lot.id).order_by(Bid.seq.desc()).limit(limit).all()
    visible = []
    for row in reversed(rows):
        if lot.format == "SEALED" and lot.state in {"OPEN", "CLOSING", "SCHEDULED"}:
            continue
        visible.append(
            {
                "seq": row.seq,
                "handle": row.handle,
                "amount": money(row.amount),
                "kind": row.kind,
                "serverTs": aware(row.server_ts).isoformat(),
            }
        )
    return visible


def my_state(session: Session, lot: Lot, bidder_id: str | None) -> dict:
    if not bidder_id:
        return {"authenticated": False}
    proxy = session.query(ProxyMax).filter_by(lot_id=lot.id, bidder_id=bidder_id).one_or_none()
    mine = (
        session.query(Bid)
        .filter_by(lot_id=lot.id, bidder_id=bidder_id)
        .order_by(Bid.amount.desc())
        .first()
    )
    award = (
        session.query(Award)
        .filter_by(lot_id=lot.id, bidder_id=bidder_id)
        .order_by(Award.offered_at.desc())
        .first()
    )
    return {
        "authenticated": True,
        "leading": lot.leader_bidder_id == bidder_id and lot.state in {"OPEN", "CLOSING"},
        "myTopBid": money(mine.amount) if mine and not (lot.format == "SEALED" and lot.state in {"OPEN", "CLOSING", "SCHEDULED"}) else (money(mine.amount) if mine else None),
        "proxyMax": money(proxy.max_halalas) if proxy else None,
        "proxyStatus": proxy.status if proxy else None,
        "awardId": award.id if award else None,
        "awardState": award.state if award else None,
    }


def verify_bid_chain(session: Session, lot: Lot) -> dict:
    rows = session.query(Bid).filter_by(lot_id=lot.id).order_by(Bid.seq.asc()).all()
    prev = lot.terms_hash or "genesis"
    for index, row in enumerate(rows, start=1):
        if row.seq != index or row.prev_hash != prev:
            return {"ok": False, "brokenAt": row.seq}
        commit = aware(row.commit_ts).isoformat()
        server = aware(row.server_ts).isoformat()
        payload = f"{prev}|{row.seq}|{row.bidder_id}|{row.amount}|{row.kind}|{commit}|{server}"
        digest = __import__("hashlib").sha256(payload.encode()).hexdigest()
        if digest != row.hash:
            return {"ok": False, "brokenAt": row.seq}
        prev = row.hash
    return {"ok": prev == (lot.last_hash or prev), "length": len(rows), "head": prev}


def _snapshot_ladder(session: Session, lot: Lot) -> list[AwardLadder]:
    existing = session.query(AwardLadder).filter_by(lot_id=lot.id).all()
    if existing:
        return sorted(existing, key=lambda row: row.rank)
    if lot.format == "SEALED":
        rows = session.query(Bid).filter_by(lot_id=lot.id, kind="SEALED").all()
        best: dict[str, Bid] = {}
        for row in rows:
            current = best.get(row.bidder_id)
            if current is None or row.amount > current.amount:
                best[row.bidder_id] = row
        ordered = sorted(best.values(), key=lambda row: (-row.amount, aware(row.commit_ts), row.seq))
        if ordered:
            lot.price = ordered[0].amount
            lot.leader_bidder_id = ordered[0].bidder_id
    else:
        book = _book(session, lot)
        book.bids = []
        # ladder() reads book.bids. Rebuild from stored rows.
        stored = session.query(Bid).filter_by(lot_id=lot.id).order_by(Bid.seq.asc()).all()
        book.bids = [
            EngineBid(
                seq=row.seq,
                bidder_id=row.bidder_id,
                handle=row.handle,
                amount=row.amount,
                kind=row.kind,
                commit_ts=aware(row.commit_ts),
                server_ts=aware(row.server_ts),
                request_id=row.request_id,
                prev_hash=row.prev_hash,
                hash=row.hash,
            )
            for row in stored
        ]
        ordered_dicts = ladder(book)
        saved = []
        for item in ordered_dicts:
            row = AwardLadder(
                lot_id=lot.id,
                rank=item["rank"],
                bidder_id=item["bidderId"],
                handle=item["handle"],
                amount=item["amount"],
                commit_ts=item["commitTs"],
            )
            session.add(row)
            saved.append(row)
        session.flush()
        return saved
    saved = []
    for index, row in enumerate(ordered, start=1):
        item = AwardLadder(
            lot_id=lot.id,
            rank=index,
            bidder_id=row.bidder_id,
            handle=row.handle,
            amount=row.amount,
            commit_ts=row.commit_ts,
        )
        session.add(item)
        saved.append(item)
    session.flush()
    return saved


def close_lot(session: Session, lot: Lot, stamp: datetime | None = None) -> None:
    stamp = stamp or now()
    if lot.state not in {"OPEN", "CLOSING"}:
        return
    if lot.end_at and aware(lot.end_at) > stamp:
        return
    if lot.format == "SEALED":
        ranks = _snapshot_ladder(session, lot)
        outcome = "NO_BIDS" if not ranks else ("RESERVE_NOT_MET" if lot.reserve_halalas and ranks[0].amount < lot.reserve_halalas else "AWARD")
    else:
        book = _book(session, lot)
        outcome = close_outcome(book)
        ranks = _snapshot_ladder(session, lot) if outcome != "NO_BIDS" else []
    lot.close_outcome = outcome
    vehicle = session.get(Vehicle, lot.vehicle_id)
    if outcome == "NO_BIDS":
        lot.state = "UNSOLD"
        lot.unsold_reason = "NO_BIDS"
        if vehicle:
            vehicle.status = "AVAILABLE"
            flags = list(vehicle.eligibility_flags or [])
            if "FAILED_AT_MINIMUM" not in flags:
                flags.append("FAILED_AT_MINIMUM")
            vehicle.eligibility_flags = flags
        _release_all_locks(session, lot)
        broadcast(session, f"lot:{lot.id}", {"type": "closed", "channel": f"lot:{lot.id}", "seq": lot.last_seq, "outcome": "NO_BIDS"})
        return
    if outcome == "RESERVE_NOT_MET":
        lot.state = "PENDING_REVIEW"
        _standby_locks(session, lot, ranks)
        broadcast(session, f"lot:{lot.id}", {"type": "closed", "channel": f"lot:{lot.id}", "seq": lot.last_seq, "outcome": "RESERVE_NOT_MET", "finalPrice": money(lot.price)})
        return
    lot.state = "AWARDED"
    broadcast(session, f"lot:{lot.id}", {"type": "closed", "channel": f"lot:{lot.id}", "seq": lot.last_seq, "outcome": "AWARD", "finalPrice": money(lot.price)})
    offer_next(session, lot, ranks, 1, stamp)


def offer_next(session: Session, lot: Lot, ranks: list[AwardLadder], start: int, stamp) -> None:
    floor = lot.reserve_halalas if lot.reserve_halalas else lot.minimum_bid
    active = session.query(Award).filter_by(lot_id=lot.id, state="OFFERED").one_or_none()
    if active:
        return
    for rank in ranks:
        if rank.rank < start:
            continue
        if rank.rank > lot.cascade_depth:
            _exhaust(session, lot, "LADDER_EXHAUSTED")
            return
        if rank.amount < floor:
            _exhaust(session, lot, "BELOW_CASCADE_FLOOR")
            return
        bidder = session.get(Bidder, rank.bidder_id)
        if bidder is None or bidder.status in {"SUSPENDED", "BLOCKED", "CLOSED"}:
            session.add(
                Award(
                    lot_id=lot.id,
                    bidder_id=rank.bidder_id,
                    rank=rank.rank,
                    price=rank.amount,
                    deposit_amount=lot.deposit_amount,
                    offered_at=stamp,
                    deadline_at=stamp,
                    original_deadline_at=stamp,
                    state="SKIPPED",
                    reason="INELIGIBLE",
                    decided_at=stamp,
                )
            )
            continue
        window = lot.deposit_window_h if rank.rank == 1 else lot.cascade_window_h
        deadline = hours(stamp, window)
        award = Award(
            lot_id=lot.id,
            bidder_id=bidder.id,
            rank=rank.rank,
            price=rank.amount,
            deposit_amount=lot.deposit_amount,
            offered_at=stamp,
            deadline_at=deadline,
            original_deadline_at=deadline,
            state="OFFERED",
        )
        session.add(award)
        session.flush()
        apply_security(session, award, bidder)
        if session.get(Vehicle, lot.vehicle_id):
            session.get(Vehicle, lot.vehicle_id).status = "RESERVED"
        lot.state = "AWARDED" if rank.rank == 1 else "CASCADING"
        _standby_locks(session, lot, ranks, holder=bidder.id)
        built = build_price(award.price)
        outstanding = award.deposit_amount - award.security_applied
        notify(
            session,
            "bidder",
            bidder.id,
            "award",
            "فزت بالمزاد" if rank.rank == 1 else "انتقل العرض إليك",
            "You won the auction" if rank.rank == 1 else "The car is offered to you",
            f"العربون المتبقي {outstanding // 100:,} ر.س خلال {window} ساعة",
            f"Deposit still to pay SAR {outstanding // 100:,} within {window} hours. Total SAR {built['grandHalalas'] // 100:,}.",
            f"/awards/{award.id}",
            bidder.locale,
        )
        return
    _exhaust(session, lot, "LADDER_EXHAUSTED")


def apply_security(session: Session, award: Award, bidder: Bidder) -> None:
    balance = security_balance(session, bidder.id)
    lot = session.get(Lot, award.lot_id)
    applied = min(lot.security_required, award.deposit_amount, balance)
    applied = max(0, applied)
    if applied:
        post_ledger(
            session,
            [
                (f"BIDDER_SECURITY:{bidder.id}", "DR", applied),
                (f"DEPOSITS_HELD:{award.id}", "CR", applied),
            ],
            "award",
            award.id,
            f"apply:{award.id}",
        )
    award.security_applied = applied
    release_lock(session, lot.id, bidder.id)
    refresh_account(session, bidder)


def _standby_locks(session: Session, lot: Lot, ranks: list[AwardLadder], holder: str | None = None) -> None:
    keep = {holder} if holder else set()
    for rank in ranks:
        if 1 <= rank.rank <= lot.cascade_depth:
            keep.add(rank.bidder_id)
    from .models import SecurityLock

    for row in session.query(SecurityLock).filter_by(lot_id=lot.id).all():
        if row.bidder_id not in keep:
            session.delete(row)
    for bidder_id in keep:
        if bidder_id:
            set_lock(session, lot.id, bidder_id, lot.security_required)


def _release_all_locks(session: Session, lot: Lot) -> None:
    from .models import SecurityLock

    for row in session.query(SecurityLock).filter_by(lot_id=lot.id).all():
        bidder = session.get(Bidder, row.bidder_id)
        session.delete(row)
        if bidder:
            refresh_account(session, bidder)


def _exhaust(session: Session, lot: Lot, reason: str) -> None:
    lot.state = "UNSOLD"
    lot.unsold_reason = reason
    vehicle = session.get(Vehicle, lot.vehicle_id)
    if vehicle:
        vehicle.status = "AVAILABLE"
    _release_all_locks(session, lot)


def lapse_award(session: Session, award: Award, reason: str = "DEADLINE") -> None:
    if award.state != "OFFERED":
        return
    stamp = now()
    award.state = "LAPSED" if reason != "DECLINED" else "DECLINED"
    award.reason = reason
    award.decided_at = stamp
    lot = session.get(Lot, award.lot_id)
    bidder = session.get(Bidder, award.bidder_id)
    if award.rank == 1 and award.security_applied:
        post_ledger(
            session,
            [
                (f"DEPOSITS_HELD:{award.id}", "DR", award.security_applied),
                ("FORFEIT_INCOME", "CR", award.security_applied),
            ],
            "award",
            award.id,
            f"forfeit:{award.id}",
        )
        _strike(session, bidder, award)
    elif award.security_applied and bidder:
        post_ledger(
            session,
            [
                (f"DEPOSITS_HELD:{award.id}", "DR", award.security_applied),
                (f"BIDDER_SECURITY:{bidder.id}", "CR", award.security_applied),
            ],
            "award",
            award.id,
            f"reverse-apply:{award.id}",
        )
    if bidder:
        release_lock(session, lot.id, bidder.id)
        refresh_account(session, bidder)
        notify(
            session,
            "bidder",
            bidder.id,
            "award-lapsed",
            "انتهت مهلة العربون" if award.state == "LAPSED" else "تم رفض العرض",
            "Deposit window lapsed" if award.state == "LAPSED" else "Offer declined",
            f"المزاد {lot.code}",
            f"Lot {lot.code}",
            f"/awards/{award.id}",
        )
    ranks = session.query(AwardLadder).filter_by(lot_id=lot.id).order_by(AwardLadder.rank.asc()).all()
    offer_next(session, lot, ranks, award.rank + 1, stamp)


def _strike(session: Session, bidder: Bidder | None, award: Award) -> None:
    if bidder is None:
        return
    from .models import Strike

    session.add(Strike(bidder_id=bidder.id, award_id=award.id, reason="RANK1_LAPSE"))
    year_ago = now() - timedelta(days=365)
    count = (
        session.query(Strike)
        .filter(Strike.bidder_id == bidder.id, Strike.created_at >= year_ago)
        .count()
    )
    # the new strike is flushed
    session.flush()
    count = session.query(Strike).filter(Strike.bidder_id == bidder.id, Strike.created_at >= year_ago).count()
    if count >= 3:
        bidder.status = "SUSPENDED"
        bidder.suspended_until = None
        bidder.block_reason = "STRIKES"
    elif count >= 2:
        bidder.status = "SUSPENDED"
        bidder.suspended_until = now() + timedelta(days=30)
        bidder.block_reason = "STRIKES"
    notify(
        session,
        "bidder",
        bidder.id,
        "strike",
        "تنبيه: عدم سداد العربون",
        "Warning: deposit not paid",
        "سُجِّلت مخالفة على الحساب وفق شروط المزاد",
        "A strike was recorded under the auction terms",
        "/account",
    )


def accept_deposit(session: Session, award: Award, payment_amount: int, authorised_at) -> None:
    if award.state != "OFFERED":
        raise DomainError("AWARD_NOT_OFFERED", 409)
    if aware(authorised_at) > aware(award.deadline_at):
        raise DomainError("AWARD_EXPIRED", 409)
    outstanding = award.deposit_amount - award.security_applied
    if payment_amount != outstanding:
        raise DomainError("INVALID_AMOUNT", 400)
    award.state = "ACCEPTED"
    award.decided_at = authorised_at
    lot = session.get(Lot, award.lot_id)
    lot.state = "SOLD"
    lot.sold_at = authorised_at
    vehicle = session.get(Vehicle, lot.vehicle_id)
    vehicle.status = "SOLD"
    bidder = session.get(Bidder, award.bidder_id)
    built = build_price(award.price)
    order = Order(
        code=f"SO-{lot.code}",
        award_id=award.id,
        lot_id=lot.id,
        bidder_id=bidder.id,
        selling_entity_id=vehicle.distributor_id,
        lane=vehicle.lane,
        price_snapshot=built,
        total_halalas=built["grandHalalas"],
        deposit_halalas=award.deposit_amount,
        balance_halalas=built["grandHalalas"] - award.deposit_amount,
        payment_mode=bidder.payment_intent,
        balance_due_at=hours(authorised_at, 24 * (10 if bidder.payment_intent == "FINANCE" else 5)),
    )
    session.add(order)
    session.flush()
    for gate in GATES:
        status = "PENDING"
        if gate == "DEPOSIT":
            status = "DONE"
        elif gate == "FINANCE" and bidder.payment_intent != "FINANCE":
            status = "DONE"
        session.add(OrderGate(order_id=order.id, gate=gate, status=status, data={}, done_at=authorised_at if status == "DONE" else None))
    _release_all_locks(session, lot)
    set_lock(session, lot.id, bidder.id, 0)
    refresh_account(session, bidder)
    _issue_invoice(session, order, built)
    notify(
        session,
        "bidder",
        bidder.id,
        "deposit-paid",
        "تم استلام العربون",
        "Deposit received",
        f"طلب الشراء {order.code}",
        f"Sales order {order.code}",
        f"/orders/{order.id}",
    )


def _issue_invoice(session: Session, order: Order, built: dict) -> None:
    from .invoices import write_invoice

    number = f"INV-{order.code}"
    path, qr = write_invoice(number, order, built)
    session.add(
        Invoice(
            order_id=order.id,
            number=number,
            invoice_type="SIMPLIFIED",
            totals=built,
            qr_tlv=qr,
            pdf_path=path,
        )
    )


def resolve_review(session: Session, lot: Lot, decision: str, counter_price: int | None = None) -> None:
    if lot.state != "PENDING_REVIEW":
        raise DomainError("LOT_NOT_OPEN", 409)
    ranks = session.query(AwardLadder).filter_by(lot_id=lot.id).order_by(AwardLadder.rank.asc()).all()
    stamp = now()
    if decision == "ACCEPT_TOP_BID":
        lot.state = "AWARDED"
        offer_next(session, lot, ranks, 1, stamp)
        return
    if decision == "COUNTER_OFFER":
        if not ranks or counter_price is None or counter_price <= ranks[0].amount:
            raise DomainError("INVALID_AMOUNT", 400)
        if lot.reserve_halalas and counter_price > lot.reserve_halalas:
            raise DomainError("INVALID_AMOUNT", 400)
        bidder = session.get(Bidder, ranks[0].bidder_id)
        award = Award(
            lot_id=lot.id,
            bidder_id=bidder.id,
            rank=1,
            price=counter_price,
            deposit_amount=lot.deposit_amount,
            offered_at=stamp,
            deadline_at=hours(stamp, 12),
            original_deadline_at=hours(stamp, 12),
            state="OFFERED",
            reason="COUNTER",
        )
        session.add(award)
        session.flush()
        apply_security(session, award, bidder)
        lot.state = "AWARDED"
        lot.price = counter_price
        return
    lot.state = "UNSOLD"
    lot.unsold_reason = decision
    vehicle = session.get(Vehicle, lot.vehicle_id)
    if vehicle:
        vehicle.status = "AVAILABLE"
    _release_all_locks(session, lot)


def tick(session: Session) -> None:
    stamp = now()
    for lot in session.query(Lot).filter(Lot.state == "SCHEDULED", Lot.start_at <= stamp).all():
        lot.state = "OPEN"
        broadcast(session, f"lot:{lot.id}", {"type": "state", "channel": f"lot:{lot.id}", "seq": lot.last_seq, "from": "SCHEDULED", "to": "OPEN"})
    for lot in session.query(Lot).filter(Lot.state == "OPEN").all():
        if lot.format == "SEALED" or lot.end_at is None:
            continue
        remaining = (aware(lot.end_at) - stamp).total_seconds()
        if remaining <= lot.soft_window_s:
            lot.state = "CLOSING"
            broadcast(session, f"lot:{lot.id}", {"type": "state", "channel": f"lot:{lot.id}", "seq": lot.last_seq, "from": "OPEN", "to": "CLOSING", "endAt": aware(lot.end_at).isoformat()})
    for lot in session.query(Lot).filter(Lot.state.in_(("OPEN", "CLOSING")), Lot.end_at <= stamp).all():
        close_lot(session, lot, stamp)
    for award in session.query(Award).filter(Award.state == "OFFERED", Award.deadline_at <= stamp).all():
        lapse_award(session, award, "DEADLINE")
    _run_bots(session, stamp)
    for bidder in session.query(Bidder).filter(Bidder.status == "SUSPENDED", Bidder.suspended_until.is_not(None)).all():
        if aware(bidder.suspended_until) and aware(bidder.suspended_until) <= stamp and bidder.block_reason == "STRIKES":
            bidder.status = "QUALIFIED" if security_balance(session, bidder.id) > 0 else "VERIFIED"
            bidder.suspended_until = None
            bidder.block_reason = ""


def _run_bots(session: Session, stamp) -> None:
    bots = session.query(Bidder).filter_by(is_bot=True, bot_active=True).all()
    for bot in bots:
        lot = session.get(Lot, bot.bot_lot_id) if bot.bot_lot_id else None
        if lot is None or lot.state not in {"OPEN", "CLOSING"}:
            continue
        remaining = (aware(lot.end_at) - stamp).total_seconds() if lot.end_at else 9999
        if bot.bot_strategy == "SNIPER" and remaining > 25:
            continue
        if time.monotonic() < _BOT_NEXT.get(bot.id, 0):
            continue
        if lot.leader_bidder_id == bot.id:
            continue
        from .domain.money import increment_halalas

        nxt = lot.minimum_bid if lot.price == 0 else lot.price + increment_halalas(lot.price)
        if nxt > bot.bot_ceiling:
            bot.bot_active = False
            continue
        try:
            place_bid(
                session,
                bot,
                lot,
                "MANUAL",
                nxt,
                request_id=new_id(),
                accept_terms=True,
                confirm_large_jump=True,
                source="BOT_DEMO",
            )
            _BOT_NEXT[bot.id] = time.monotonic() + (3.0 if bot.bot_strategy == "AGGRESSIVE" else 1.0)
        except DomainError as exc:
            if exc.code not in {"BELOW_INCREMENT", "CANNOT_OUTBID_SELF", "LOT_NOT_OPEN", "LOT_CLOSED"}:
                bot.bot_active = False
