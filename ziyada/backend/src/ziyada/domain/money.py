"""Integer money. 1 SAR = 100 halalas. Never use floats for money."""

from __future__ import annotations

SAR = 100  # halalas


class DomainError(Exception):
    def __init__(self, code: str, status: int = 422, **extra: object) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.extra = extra


def sar(amount_sar: int) -> int:
    return amount_sar * SAR


def to_sar_str(halalas: int) -> str:
    sign = "-" if halalas < 0 else ""
    n = abs(halalas)
    return f"{sign}{n // SAR:,}.{n % SAR:02d}"


def money(halalas: int, currency: str = "SAR") -> dict:
    return {"amountHalalas": str(halalas), "currency": currency}


def mul_bp(amount_halalas: int, basis_points: int) -> int:
    """Half-up to the halala. basis_points: 150 = 1.50%, 1500 = 15.00%."""
    if amount_halalas < 0:
        return -mul_bp(-amount_halalas, basis_points)
    return (amount_halalas * basis_points + 5_000) // 10_000


def deposit_halalas(minimum_bid_halalas: int) -> int:
    """10% of the minimum bid, rounded up to the next SAR 1,000."""
    raw = (minimum_bid_halalas + 9) // 10
    step = sar(1_000)
    if raw % step == 0:
        return raw
    return (raw // step + 1) * step


def bidding_limit(security_balance_halalas: int, multiplier: int = 20, cap_halalas: int = 0) -> int:
    limit = (security_balance_halalas * multiplier) // 1
    # floor of the product; both inputs are already integers
    if cap_halalas > 0:
        limit = min(limit, cap_halalas)
    return max(0, limit)


# Default increment ladder LADDER-STD v1, bounds in SAR inclusive, increment in SAR.
DEFAULT_LADDER_SAR: list[tuple[int, int | None, int]] = [
    (0, 49_999, 250),
    (50_000, 99_999, 500),
    (100_000, 249_999, 1_000),
    (250_000, 499_999, 2_500),
    (500_000, None, 5_000),
]


def increment_halalas(price_halalas: int, ladder: list[tuple[int, int | None, int]] | None = None) -> int:
    sar_price = price_halalas // SAR
    for start, end, step in ladder or DEFAULT_LADDER_SAR:
        if sar_price >= start and (end is None or sar_price <= end):
            return step * SAR
    return 5_000 * SAR


def require_whole_riyals(halalas: int) -> None:
    if halalas <= 0 or halalas % SAR != 0:
        raise DomainError("INVALID_AMOUNT", 400)
