"""ZATCA-style simplified invoice. The QR is the Phase-1 TLV payload. Nothing is submitted."""

from __future__ import annotations

import base64
from pathlib import Path

import qrcode
from fpdf import FPDF

from .db import DATA_DIR
from .domain.money import to_sar_str

FONT = Path(__file__).resolve().parents[2] / "assets" / "IBMPlexSansArabic-Regular.ttf"
FONT_BOLD = Path(__file__).resolve().parents[2] / "assets" / "IBMPlexSansArabic-SemiBold.ttf"


def tlv(seller: str, vat: str, stamp: str, total: str, vat_amount: str) -> str:
    def field(tag: int, value: str) -> bytes:
        raw = value.encode()
        return bytes([tag, len(raw)]) + raw

    payload = b"".join(
        [
            field(1, seller),
            field(2, vat),
            field(3, stamp),
            field(4, total),
            field(5, vat_amount),
        ]
    )
    return base64.b64encode(payload).decode()


def write_invoice(number: str, order, built: dict) -> tuple[str, str]:
    folder = DATA_DIR / "invoices"
    folder.mkdir(parents=True, exist_ok=True)
    total = to_sar_str(built["grandHalalas"])
    vat = to_sar_str(built["vatHalalas"])
    stamp = order.created_at.isoformat()
    qr = tlv("Demo Distributor", "300000000000003", stamp, total, vat)
    image = qrcode.make(qr)
    png = folder / f"{number}.png"
    image.save(png)
    pdf = FPDF()
    pdf.add_page()
    if FONT.exists():
        pdf.add_font("Plex", "", str(FONT))
        pdf.add_font("Plex", "B", str(FONT_BOLD if FONT_BOLD.exists() else FONT))
        pdf.set_font("Plex", "B", 18)
    else:
        pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "Ziyada  |  Simplified tax invoice (demo)", new_line=True)
    pdf.set_font("Plex" if FONT.exists() else "Helvetica", "", 12)
    pdf.cell(0, 8, f"Invoice {number}", new_line=True)
    pdf.cell(0, 8, "Seller: Demo Distributor    VAT 300000000000003", new_line=True)
    pdf.cell(0, 8, f"Order {order.code}    Not submitted to ZATCA", new_line=True)
    pdf.ln(4)
    for line in built["lines"]:
        label = line["code"]
        pdf.cell(120, 8, label)
        pdf.cell(0, 8, to_sar_str(line["amountHalalas"]), new_line=True)
        if line["vatHalalas"]:
            pdf.cell(120, 8, f"  VAT 15% on {label}")
            pdf.cell(0, 8, to_sar_str(line["vatHalalas"]), new_line=True)
    pdf.set_font("Plex" if FONT.exists() else "Helvetica", "B", 14)
    pdf.cell(120, 10, "Total SAR")
    pdf.cell(0, 10, total, new_line=True)
    pdf.image(str(png), x=10, y=pdf.get_y() + 4, w=40)
    path = folder / f"{number}.pdf"
    pdf.output(str(path))
    return str(path), qr
