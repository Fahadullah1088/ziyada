"""Timed-ascending bid engine (BR-AUC-02, BR-AUC-03, BR-AUC-04).

One call to `place` is one bidder action. It may append up to three bid rows.
The caller supplies server time `t`. Device clocks are never read here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .money import DomainError, increment_halalas


@dataclass
class Bid:
    seq: int
    bidder_id: str
    handle: int
    amount: int
    kind: str  # MANUAL | PROXY_AUTO | SEALED | RETRACTION
    commit_ts: datetime
    server_ts: datetime
    request_id: str
    prev_hash: str
    hash: str


@dataclass
class Proxy:
    bidder_id: str
    max_halalas: int
    commit_ts: datetime


@dataclass
class LotBook:
    minimum_bid: int
    reserve: int | None = None
    proxy_jumps_to_reserve: bool = True
    price: int = 0
    leader: str | None = None
    leader_max: int = 0
    leader_commit: datetime | None = None
    end_at: datetime | None = None
    hard_close_at: datetime | None = None
    scheduled_end_at: datetime | None = None
    state: str = "OPEN"
    extension_count: int = 0
    soft_window: timedelta = timedelta(seconds=120)
    extension: timedelta = timedelta(seconds=120)
    last_seq: int = 0
    last_hash: str = ""
    terms_hash: str = "genesis"
    bids: list[Bid] = field(default_factory=list)
    proxies: dict[str, Proxy] = field(default_factory=dict)
    handles: dict[str, int] = field(default_factory=dict)
    next_handle: int = 1
    format: str = "TIMED_ASCENDING"

    def handle_for(self, bidder_id: str) -> int:
        if bidder_id not in self.handles:
            self.handles[bidder_id] = self.next_handle
            self.next_handle += 1
        return self.handles[bidder_id]

    @property
    def min_next(self) -> int:
        if self.leader is None:
            return self.minimum_bid
        return self.price + increment_halalas(self.price)

    @property
    def reserve_status(self) -> str:
        if self.reserve is None:
            return "NO_RESERVE"
        if self.price >= self.reserve and self.leader is not None:
            return "RESERVE_MET"
        return "RESERVE_NOT_MET"


def _hash(prev: str, seq: int, bidder_id: str, amount: int, kind: str, commit: datetime, server: datetime) -> str:
    import hashlib

    payload = f"{prev}|{seq}|{bidder_id}|{amount}|{kind}|{commit.isoformat()}|{server.isoformat()}"
    return hashlib.sha256(payload.encode()).hexdigest()


def _append(
    book: LotBook,
    bidder_id: str,
    amount: int,
    kind: str,
    commit_ts: datetime,
    server_ts: datetime,
    request_id: str,
) -> Bid:
    book.last_seq += 1
    prev = book.last_hash or book.terms_hash
    digest = _hash(prev, book.last_seq, bidder_id, amount, kind, commit_ts, server_ts)
    row = Bid(
        seq=book.last_seq,
        bidder_id=bidder_id,
        handle=book.handle_for(bidder_id),
        amount=amount,
        kind=kind,
        commit_ts=commit_ts,
        server_ts=server_ts,
        request_id=request_id,
        prev_hash=prev,
        hash=digest,
    )
    book.bids.append(row)
    book.last_hash = digest
    book.price = amount
    return row


def _jump_to_reserve(book: LotBook, price: int, max_amount: int, kind: str) -> int:
    if (
        book.reserve is not None
        and price < book.reserve
        and kind == "PROXY"
        and book.proxy_jumps_to_reserve
        and max_amount >= book.reserve
    ):
        return book.reserve
    return price


def _row_kind(action_kind: str) -> str:
    return "PROXY_AUTO" if action_kind == "PROXY" else action_kind


def place(
    book: LotBook,
    bidder_id: str,
    kind: str,
    amount: int,
    t: datetime,
    request_id: str,
    *,
    confirm_large_jump: bool = False,
) -> dict:
    """Apply one MANUAL or PROXY action. Mutates `book` only after validation succeeds."""
    if book.format == "SEALED":
        raise DomainError("LOT_NOT_OPEN", 409)
    if book.state not in {"OPEN", "CLOSING"}:
        raise DomainError("LOT_NOT_OPEN", 409)
    if book.end_at is not None and t >= book.end_at:
        raise DomainError("LOT_CLOSED", 409)
    if kind not in {"MANUAL", "PROXY"}:
        raise DomainError("VALIDATION_FAILED", 400)
    if amount <= 0 or amount % 100 != 0:
        raise DomainError("INVALID_AMOUNT", 400)

    before_len = len(book.bids)
    extended = False
    reopened = False

    if book.leader is None:
        if amount < book.minimum_bid:
            raise DomainError("BELOW_MINIMUM", 422, minNext=book.minimum_bid)
        reference = book.minimum_bid
        if kind == "MANUAL" and amount > (reference * 3) // 2 and not confirm_large_jump:
            raise DomainError("CONFIRM_LARGE_JUMP", 422)
        price = amount if kind == "MANUAL" else book.minimum_bid
        price = _jump_to_reserve(book, price, amount, kind)
        commit = t
        _append(book, bidder_id, price, _row_kind(kind), commit, t, request_id)
        book.leader = bidder_id
        book.leader_max = amount
        book.leader_commit = t
        if kind == "PROXY":
            book.proxies[bidder_id] = Proxy(bidder_id, amount, t)
    elif bidder_id == book.leader:
        if kind == "MANUAL":
            raise DomainError("CANNOT_OUTBID_SELF", 422)
        if amount <= book.leader_max:
            raise DomainError("PROXY_NOT_RAISED", 422)
        book.leader_max = amount
        book.leader_commit = book.proxies[bidder_id].commit_ts if bidder_id in book.proxies else t
        # raising keeps the original commitment time for the previous amount,
        # and the new max is committed at t (the leader's commit for tie-break is the latest raise)
        book.leader_commit = t
        book.proxies[bidder_id] = Proxy(bidder_id, amount, t)
        jumped = _jump_to_reserve(book, book.price, amount, "PROXY")
        if jumped > book.price:
            _append(book, bidder_id, jumped, "PROXY_AUTO", t, t, request_id)
    else:
        min_next = book.price + increment_halalas(book.price)
        if amount < min_next:
            raise DomainError("BELOW_INCREMENT", 422, minNext=min_next)
        reference = book.price
        if kind == "MANUAL" and amount > (reference * 3) // 2 and not confirm_large_jump:
            raise DomainError("CONFIRM_LARGE_JUMP", 422)
        if kind == "PROXY":
            previous = book.proxies.get(bidder_id)
            if previous is not None and amount <= previous.max_halalas:
                raise DomainError("PROXY_NOT_RAISED", 422)
            book.proxies[bidder_id] = Proxy(bidder_id, amount, t)

        leader_max = book.leader_max
        leader_id = book.leader
        assert leader_id is not None
        leader_commit = book.leader_commit or t
        if amount > leader_max:
            if leader_max > book.price:
                _append(book, leader_id, leader_max, "PROXY_AUTO", leader_commit, t, request_id)
            if kind == "MANUAL":
                price = amount
            else:
                step = increment_halalas(leader_max)
                price = max(min_next, min(amount, leader_max + step))
            price = _jump_to_reserve(book, price, amount, kind)
            _append(book, bidder_id, price, _row_kind(kind), t, t, request_id)
            book.leader = bidder_id
            book.leader_max = amount
            book.leader_commit = t
        elif amount == leader_max:
            _append(book, bidder_id, amount, _row_kind(kind), t, t, request_id)
            _append(book, leader_id, leader_max, "PROXY_AUTO", leader_commit, t, request_id)
            # leader unchanged; price is leader_max
        else:
            _append(book, bidder_id, amount, _row_kind(kind), t, t, request_id)
            step = increment_halalas(amount)
            answer = min(leader_max, amount + step)
            _append(book, leader_id, answer, "PROXY_AUTO", leader_commit, t, request_id)

    if book.end_at is not None and book.hard_close_at is not None and len(book.bids) > before_len:
        if book.end_at - t <= book.soft_window:
            new_end = min(book.end_at + book.extension, book.hard_close_at)
            if new_end > book.end_at:
                book.end_at = new_end
                book.extension_count += 1
                extended = True
        if book.state == "CLOSING" and book.end_at - t > book.soft_window:
            book.state = "OPEN"
            reopened = True

    return {
        "leading": book.leader == bidder_id,
        "price": book.price,
        "minNext": book.min_next,
        "extended": extended,
        "reopened": reopened,
        "newBids": book.bids[before_len:],
        "reserveStatus": book.reserve_status,
        "extensionCount": book.extension_count,
    }


def verify_chain(book: LotBook) -> bool:
    prev = book.terms_hash
    for i, row in enumerate(book.bids, start=1):
        if row.seq != i or row.prev_hash != prev:
            return False
        expect = _hash(prev, row.seq, row.bidder_id, row.amount, row.kind, row.commit_ts, row.server_ts)
        if row.hash != expect:
            return False
        prev = row.hash
    return prev == (book.last_hash or book.terms_hash)


def ladder(book: LotBook) -> list[dict]:
    """One row per bidder: highest recorded amount, earliest commit to that amount."""
    best: dict[str, Bid] = {}
    for row in book.bids:
        if row.kind == "RETRACTION":
            continue
        current = best.get(row.bidder_id)
        if current is None or row.amount > current.amount or (
            row.amount == current.amount and row.commit_ts < current.commit_ts
        ):
            best[row.bidder_id] = row
    rows = sorted(best.values(), key=lambda r: (-r.amount, r.commit_ts, r.seq))
    return [
        {
            "rank": i,
            "bidderId": row.bidder_id,
            "handle": row.handle,
            "amount": row.amount,
            "commitTs": row.commit_ts,
        }
        for i, row in enumerate(rows, start=1)
    ]


def close_outcome(book: LotBook) -> str:
    if book.leader is None:
        return "NO_BIDS"
    if book.reserve is not None and book.price < book.reserve:
        return "RESERVE_NOT_MET"
    return "AWARD"
