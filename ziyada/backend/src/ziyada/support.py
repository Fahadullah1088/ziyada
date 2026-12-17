"""Ledger, notifications, audit chain, exposure and the bits every module shares."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .domain.money import DomainError, bidding_limit, sar
from .models import (
    AppSetting,
    AuditEvent,
    Award,
    Bidder,
    BidderAccount,
    LedgerEntry,
    Lot,
    Notification,
    SecurityLock,
    new_id,
    utcnow,
)

RETAIL_CAP = sar(1_000_000)
CORPORATE_CAP = sar(10_000_000)
LIMIT_MULTIPLIER = 20


def aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def now() -> datetime:
    return datetime.now(timezone.utc)


def settings(session: Session) -> AppSetting:
    row = session.get(AppSetting, 1)
    if row is None:
        row = AppSetting(id=1, templates={})
        session.add(row)
        session.flush()
    return row


def broadcast(session: Session, channel: str, message: dict) -> None:
    message = {**message, "serverTime": now().isoformat()}
    session.info.setdefault("broadcast", []).append((channel, message))


def notify(
    session: Session,
    recipient_type: str,
    recipient_id: str,
    key: str,
    title_ar: str,
    title_en: str,
    body_ar: str,
    body_en: str,
    link: str = "",
    locale: str = "ar",
) -> None:
    for channel in ("IN_APP", "EMAIL"):
        session.add(
            Notification(
                recipient_type=recipient_type,
                recipient_id=recipient_id,
                template_key=key,
                channel=channel,
                locale=locale,
                title_ar=title_ar,
                title_en=title_en,
                body_ar=body_ar,
                body_en=body_en,
                link=link,
                status="SENT",
            )
        )
    if recipient_type == "bidder":
        broadcast(
            session,
            f"user:{recipient_id}",
            {"type": "notification", "templateKey": key, "title": title_ar, "deepLink": link},
        )


def audit(
    session: Session,
    actor_type: str,
    actor_id: str,
    role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    before: dict | None = None,
    after: dict | None = None,
    reason: str = "",
) -> None:
    previous = session.query(AuditEvent).order_by(AuditEvent.occurred_at.desc()).first()
    prev_hash = previous.hash if previous else "genesis"
    stamp = now().isoformat()
    raw = json.dumps(
        {
            "prev": prev_hash,
            "at": stamp,
            "actor": actor_id,
            "action": action,
            "entity": entity_id,
            "after": after or {},
        },
        sort_keys=True,
        default=str,
    )
    digest = hashlib.sha256(raw.encode()).hexdigest()
    session.add(
        AuditEvent(
            occurred_at=now(),
            actor_type=actor_type,
            actor_id=actor_id,
            role=role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before=before,
            after=after,
            reason=reason,
            prev_hash=prev_hash,
            hash=digest,
        )
    )


def post_ledger(
    session: Session,
    legs: list[tuple[str, str, int]],
    ref_type: str,
    ref_id: str,
    idempotency_ref: str,
) -> str | None:
    existing = session.query(LedgerEntry).filter_by(idempotency_ref=f"{idempotency_ref}:0").first()
    if existing:
        return existing.posting_id
    debits = sum(amount for _, direction, amount in legs if direction == "DR")
    credits = sum(amount for _, direction, amount in legs if direction == "CR")
    if debits != credits or debits <= 0:
        raise DomainError("VALIDATION_FAILED", 400)
    posting = new_id()
    for index, (account, direction, amount) in enumerate(legs):
        session.add(
            LedgerEntry(
                posting_id=posting,
                account_code=account,
                direction=direction,
                amount=amount,
                ref_type=ref_type,
                ref_id=ref_id,
                idempotency_ref=f"{idempotency_ref}:{index}",
            )
        )
    session.flush()
    return posting


def security_balance(session: Session, bidder_id: str) -> int:
    account = f"BIDDER_SECURITY:{bidder_id}"
    rows = session.query(LedgerEntry).filter_by(account_code=account).all()
    total = 0
    for row in rows:
        total += row.amount if row.direction == "CR" else -row.amount
    return total


def locked_amount(session: Session, bidder_id: str) -> int:
    return sum(row.amount for row in session.query(SecurityLock).filter_by(bidder_id=bidder_id))


def refresh_account(session: Session, bidder: Bidder) -> BidderAccount:
    account = session.get(BidderAccount, bidder.id)
    if account is None:
        account = BidderAccount(bidder_id=bidder.id)
        session.add(account)
    balance = security_balance(session, bidder.id)
    cap = CORPORATE_CAP if bidder.type == "CORPORATE" else RETAIL_CAP
    account.security_balance = balance
    account.locked = locked_amount(session, bidder.id)
    account.exposure = exposure_of(session, bidder.id)
    account.limit_halalas = bidding_limit(balance, LIMIT_MULTIPLIER, cap)
    if bidder.status == "QUALIFIED" and balance <= 0:
        bidder.status = "VERIFIED"
    if bidder.status == "VERIFIED" and balance > 0 and bidder.auction_terms_version:
        bidder.status = "QUALIFIED"
    session.flush()
    return account


def exposure_of(session: Session, bidder_id: str) -> int:
    total = 0
    leading = (
        session.query(Lot)
        .filter(Lot.leader_bidder_id == bidder_id, Lot.state.in_(("OPEN", "CLOSING")))
        .all()
    )
    for lot in leading:
        if lot.format == "SEALED":
            continue
        total += max(lot.price, lot.leader_max)
    sealed = (
        session.query(Lot)
        .filter(Lot.format == "SEALED", Lot.state.in_(("OPEN", "CLOSING", "SCHEDULED")))
        .all()
    )
    from .models import Bid

    for lot in sealed:
        top = (
            session.query(Bid)
            .filter_by(lot_id=lot.id, bidder_id=bidder_id, kind="SEALED")
            .order_by(Bid.amount.desc())
            .first()
        )
        if top:
            total += top.amount
    reviews = session.query(Lot).filter(Lot.state == "PENDING_REVIEW").all()
    from .models import AwardLadder

    for lot in reviews:
        top = session.query(AwardLadder).filter_by(lot_id=lot.id, rank=1).one_or_none()
        if top and top.bidder_id == bidder_id:
            total += top.amount
    offered = session.query(Award).filter_by(bidder_id=bidder_id, state="OFFERED").all()
    total += sum(row.price for row in offered)
    return total


def commitment_on(session: Session, bidder_id: str, lot: Lot) -> int:
    if lot.format == "SEALED":
        from .models import Bid

        top = (
            session.query(Bid)
            .filter_by(lot_id=lot.id, bidder_id=bidder_id, kind="SEALED")
            .order_by(Bid.amount.desc())
            .first()
        )
        return top.amount if top else 0
    if lot.leader_bidder_id == bidder_id and lot.state in {"OPEN", "CLOSING"}:
        return max(lot.price, lot.leader_max)
    return 0


def set_lock(session: Session, lot_id: str, bidder_id: str, amount: int) -> None:
    row = session.get(SecurityLock, {"lot_id": lot_id, "bidder_id": bidder_id})
    if amount <= 0:
        if row:
            session.delete(row)
        return
    if row is None:
        session.add(SecurityLock(lot_id=lot_id, bidder_id=bidder_id, amount=amount))
    else:
        row.amount = amount
    session.flush()


def release_lock(session: Session, lot_id: str, bidder_id: str) -> None:
    row = session.get(SecurityLock, {"lot_id": lot_id, "bidder_id": bidder_id})
    if row:
        session.delete(row)
        session.flush()


def hours(value: datetime, count: int) -> datetime:
    return value + timedelta(hours=count)
