"""SRS worked examples: fees (3.6.1), proxy (3.4.3), deposit (D4), soft close (BR-AUC-04)."""

from datetime import datetime, timedelta, timezone

import pytest

from ziyada.domain.auction import LotBook, close_outcome, ladder, place, verify_chain
from ziyada.domain.fees import build_price
from ziyada.domain.money import DomainError, bidding_limit, deposit_halalas, increment_halalas, sar


T0 = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def book(**kwargs) -> LotBook:
    end = T0 + timedelta(hours=2)
    defaults = dict(
        minimum_bid=sar(95_000),
        end_at=end,
        scheduled_end_at=end,
        hard_close_at=end + timedelta(minutes=30),
        terms_hash="terms",
    )
    defaults.update(kwargs)
    return LotBook(**defaults)


def test_fee_worked_example_matches_srs():
    built = build_price(sar(98_500))
    assert built["premiumHalalas"] == 147_750
    assert built["vatHalalas"] == 1_477_500 + 22_163 + 18_000
    assert built["grandHalalas"] == 11_675_413


def test_deposit_rounds_up_to_thousand_sar():
    assert deposit_halalas(sar(95_000)) == sar(10_000)
    assert deposit_halalas(sar(100_000)) == sar(10_000)
    assert deposit_halalas(sar(100_001)) == sar(11_000)


def test_limit_is_security_times_twenty():
    assert bidding_limit(sar(10_000)) == sar(200_000)
    assert bidding_limit(sar(100_000), cap_halalas=sar(1_000_000)) == sar(1_000_000)


def test_increment_boundaries():
    assert increment_halalas(sar(49_999)) == sar(250)
    assert increment_halalas(sar(50_000)) == sar(500)
    assert increment_halalas(sar(99_999)) == sar(500)
    assert increment_halalas(sar(100_000)) == sar(1_000)
    assert increment_halalas(sar(500_000)) == sar(5_000)


def test_proxy_worked_example():
    b = book()
    place(b, "A", "PROXY", sar(100_000), T0, "a1")
    assert b.leader == "A" and b.price == sar(95_000)

    place(b, "B", "MANUAL", sar(96_000), T0 + timedelta(seconds=10), "b1")
    assert [row.amount for row in b.bids] == [sar(95_000), sar(96_000), sar(96_500)]
    assert b.leader == "A" and b.price == sar(96_500)
    assert [row.kind for row in b.bids] == ["PROXY_AUTO", "MANUAL", "PROXY_AUTO"]

    place(b, "B", "PROXY", sar(100_000), T0 + timedelta(seconds=20), "b2")
    assert b.leader == "A" and b.price == sar(100_000)
    ranks = ladder(b)
    assert ranks[0]["bidderId"] == "A"
    assert ranks[0]["amount"] == sar(100_000)
    assert ranks[1]["bidderId"] == "B"

    place(b, "C", "MANUAL", sar(101_000), T0 + timedelta(seconds=30), "c1")
    assert b.leader == "C" and b.price == sar(101_000)
    assert verify_chain(b)
    assert ladder(b)[0]["bidderId"] == "C"


def test_replay_matches_live_book():
    actions = [
        ("A", "PROXY", sar(100_000), T0, "a1"),
        ("B", "MANUAL", sar(96_000), T0 + timedelta(seconds=10), "b1"),
        ("B", "PROXY", sar(100_000), T0 + timedelta(seconds=20), "b2"),
        ("C", "MANUAL", sar(101_000), T0 + timedelta(seconds=30), "c1"),
    ]
    live = book()
    replay = book()
    for args in actions:
        place(live, *args)
        place(replay, *args)
    assert live.leader == replay.leader == "C"
    assert live.price == replay.price == sar(101_000)
    assert [(r.seq, r.bidder_id, r.amount, r.kind) for r in live.bids] == [
        (r.seq, r.bidder_id, r.amount, r.kind) for r in replay.bids
    ]


def test_soft_close_extends_and_stops_at_ceiling():
    end = T0 + timedelta(seconds=90)
    b = book(end_at=end, scheduled_end_at=end, hard_close_at=end + timedelta(seconds=120))
    place(b, "A", "MANUAL", sar(95_000), T0, "a1")
    assert b.extension_count == 1
    assert b.end_at == end + timedelta(seconds=120)
    # already at the hard ceiling: a later bid must not move the clock
    place(b, "B", "MANUAL", sar(95_500), T0 + timedelta(seconds=10), "b1")
    assert b.extension_count == 1
    assert b.end_at == end + timedelta(seconds=120)


def test_closing_reopens_when_extension_leaves_the_window():
    end = T0 + timedelta(seconds=60)
    b = book(end_at=end, state="CLOSING", hard_close_at=end + timedelta(hours=1))
    place(b, "A", "MANUAL", sar(95_000), T0, "a1")
    assert b.state == "OPEN"
    assert b.end_at == end + timedelta(seconds=120)


def test_bid_at_or_after_end_is_rejected():
    b = book(end_at=T0)
    with pytest.raises(DomainError) as exc:
        place(b, "A", "MANUAL", sar(95_000), T0, "a1")
    assert exc.value.code == "LOT_CLOSED"
    assert b.bids == []


def test_leader_cannot_manual_bid_and_proxy_cannot_drop():
    b = book()
    place(b, "A", "PROXY", sar(100_000), T0, "a1")
    with pytest.raises(DomainError) as exc:
        place(b, "A", "MANUAL", sar(96_000), T0 + timedelta(seconds=1), "a2")
    assert exc.value.code == "CANNOT_OUTBID_SELF"
    with pytest.raises(DomainError) as exc2:
        place(b, "A", "PROXY", sar(99_000), T0 + timedelta(seconds=1), "a3")
    assert exc2.value.code == "PROXY_NOT_RAISED"


def test_below_increment_reports_min_next():
    b = book()
    place(b, "A", "MANUAL", sar(95_000), T0, "a1")
    with pytest.raises(DomainError) as exc:
        place(b, "B", "MANUAL", sar(95_250), T0 + timedelta(seconds=1), "b1")
    assert exc.value.code == "BELOW_INCREMENT"
    assert exc.value.extra["minNext"] == sar(95_500)


def test_large_jump_needs_confirmation():
    b = book()
    with pytest.raises(DomainError) as exc:
        place(b, "A", "MANUAL", sar(200_000), T0, "a1")
    assert exc.value.code == "CONFIRM_LARGE_JUMP"
    place(b, "A", "MANUAL", sar(200_000), T0, "a1", confirm_large_jump=True)
    assert b.price == sar(200_000)


def test_close_outcomes():
    empty = book()
    assert close_outcome(empty) == "NO_BIDS"
    met = book(reserve=sar(96_000))
    place(met, "A", "MANUAL", sar(96_000), T0, "a1")
    assert close_outcome(met) == "AWARD"
    assert met.reserve_status == "RESERVE_MET"
    short = book(reserve=sar(110_000))
    place(short, "A", "MANUAL", sar(95_000), T0, "a1")
    assert close_outcome(short) == "RESERVE_NOT_MET"
    assert short.reserve_status == "RESERVE_NOT_MET"


def test_proxy_jump_to_reserve_does_not_reveal_above_the_max():
    b = book(reserve=sar(97_000))
    place(b, "A", "PROXY", sar(100_000), T0, "a1")
    assert b.price == sar(97_000)
    assert b.reserve_status == "RESERVE_MET"
    assert b.leader_max == sar(100_000)


def test_earlier_equal_proxy_keeps_the_lead_on_the_ladder():
    b = book()
    place(b, "A", "PROXY", sar(100_000), T0, "a1")
    place(b, "B", "PROXY", sar(100_000), T0 + timedelta(seconds=5), "b1")
    assert b.leader == "A"
    assert b.price == sar(100_000)
    assert ladder(b)[0]["bidderId"] == "A"
