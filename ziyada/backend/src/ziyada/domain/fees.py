"""Price build-up. Integer halalas, VAT per line, half-up. FS-STD v1."""

from __future__ import annotations

from .money import mul_bp, sar


def buyer_premium(hammer_halalas: int, bp: int = 150, minimum: int | None = None, maximum: int | None = None) -> int:
    raw = mul_bp(hammer_halalas, bp)
    minimum = sar(500) if minimum is None else minimum
    maximum = sar(5_000) if maximum is None else maximum
    return min(max(raw, minimum), maximum)


def build_price(
    hammer_halalas: int,
    *,
    delivery_halalas: int = 0,
    gov_halalas: int | None = None,
    doc_fee_halalas: int | None = None,
    vat_bp: int = 1_500,
    premium_bp: int = 150,
) -> dict:
    doc = sar(1_200) if doc_fee_halalas is None else doc_fee_halalas
    gov = sar(400) if gov_halalas is None else gov_halalas
    premium = buyer_premium(hammer_halalas, premium_bp)
    lines_taxable = [
        ("vehicle", hammer_halalas),
        ("premium", premium),
        ("documentation", doc),
        ("delivery", delivery_halalas),
    ]
    lines = []
    vat_total = 0
    for code, amount in lines_taxable:
        vat = mul_bp(amount, vat_bp) if amount else 0
        vat_total += vat
        lines.append({"code": code, "amountHalalas": amount, "vatHalalas": vat, "vatable": True})
    lines.append({"code": "government", "amountHalalas": gov, "vatHalalas": 0, "vatable": False})
    taxable = sum(a for _, a in lines_taxable)
    grand = taxable + vat_total + gov
    return {
        "lines": lines,
        "taxableHalalas": taxable,
        "vatHalalas": vat_total,
        "governmentHalalas": gov,
        "grandHalalas": grand,
        "hammerHalalas": hammer_halalas,
        "premiumHalalas": premium,
        "documentationHalalas": doc,
        "deliveryHalalas": delivery_halalas,
    }
