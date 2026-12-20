"""Pitch scenario. Catalogue photography is from the Wallan brand sites. Identities and payments stay fictional."""

from __future__ import annotations

import hashlib
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from .auth import hash_password
from .db import Base, engine
from .domain.fees import build_price
from .domain.money import deposit_halalas, sar
from .models import (
    Agreement,
    AppSetting,
    Award,
    Bidder,
    Distributor,
    RefreshToken,
    Lot,
    Order,
    OrderGate,
    User,
    UserRole,
    Vehicle,
    new_id,
)
from .support import post_ledger, refresh_account
from .trade import GATES

PASSWORD = "ZiyadaDemo!2026"
TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
NOW = datetime.now(timezone.utc)


def stable_id(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://ziyada.demo/{key}"))

CATALOGUE = [
    ("ZY-DEMO-01", "Hyundai", "هيونداي", "Tucson", "توسان", "Premium", "بريميوم", "SUV", 2026, "Green", "أخضر", 140, 128_000, 95_000, 110_000, "A", 45, "#0E3B32"),
    ("ZY-DEMO-02", "Hyundai", "هيونداي", "Sonata", "سوناتا", "Smart", "سمارت", "Sedan", 2026, "Silver", "فضي", 96, 89_000, 72_000, 78_000, "A", 25, "#C5CCD3"),
    ("ZY-DEMO-03", "Renault", "رينو", "Koleos", "كوليوس", "Iconic", "أيكونك", "SUV", 2026, "Bronze", "برونزي", 160, 112_000, 90_000, 99_000, "A", 40, "#8A5A32"),
    ("ZY-DEMO-04", "Renault", "رينو", "Megane", "ميجان", "Sedan", "سيدان", "Sedan", 2026, "Blue", "أزرق", 70, 104_000, 86_000, None, "A", 18, "#1F4E79"),
    ("ZY-DEMO-05", "Geely", "جيلي", "Monjaro", "مونجارو", "GF", "جي إف", "SUV", 2026, "Green", "أخضر", 188, 136_000, 108_000, 120_000, "B", 55, "#0E3B32"),
    ("ZY-DEMO-06", "Geely", "جيلي", "Coolray", "كولراي", "GL", "جي إل", "SUV", 2026, "White", "أبيض", 44, 76_000, 62_000, 68_000, "A", 90, "#F4F6F8"),
    ("ZY-DEMO-07", "Geely", "جيلي", "Preface", "بريفيس", "GL", "جي إل", "Sedan", 2026, "Black", "أسود", 110, 92_000, 75_000, 82_000, "A", 12, "#1D2939"),
    ("ZY-DEMO-08", "Hyundai", "هيونداي", "Santa Fe", "سانتا في", "Calligraphy", "كاليغرافي", "SUV", 2026, "Bronze", "برونزي", 210, 119_000, 88_000, 96_000, "A", 70, "#8A5A32"),
    ("ZY-DEMO-09", "Renault", "رينو", "Duster", "داستر", "Journey", "جورني", "SUV", 2026, "Green", "أخضر", 80, 107_000, 86_000, None, "B", 30, "#3F4A3C"),
    ("ZY-DEMO-10", "Renault", "رينو", "Arkana", "أركانا", "Techno", "تكنو", "Crossover", 2026, "Grey", "رمادي", 130, 118_000, 96_000, 105_000, "A", 25, "#667085"),
    ("ZY-DEMO-11", "Geely", "جيلي", "Starray", "ستاراي", "Comfort", "كمفورت", "SUV", 2026, "Silver", "فضي", 60, 149_000, 122_000, 132_000, "A", 120, "#D0D5DD"),
    ("ZY-SEAL-01", "Hyundai", "هيونداي", "Palisade", "باليسيد", "Fleet", "أساطيل", "SUV", 2026, "Green", "أخضر", 30, 125_000, 100_000, 108_000, "A", 180, "#0E3B32"),
]


def wipe(session: Session) -> None:
    session.execute(text("PRAGMA foreign_keys=OFF"))
    for table in reversed(Base.metadata.sorted_tables):
        if table.name == "refresh_token":
            continue
        session.execute(table.delete())
    session.execute(text("PRAGMA foreign_keys=ON"))
    session.flush()


def ensure(session: Session) -> None:
    Base.metadata.create_all(bind=engine)
    if session.query(Distributor).count() == 0:
        seed(session)


def seed(session: Session) -> None:
    operator = Distributor(
        id=stable_id("distributor-operator"),
        kind="OPERATOR",
        legal_name_ar="الوكيل التجريبي",
        legal_name_en="Demo Distributor",
        cr_number="1010000001",
        vat_number="300000000000003",
        branding={"displayAr": "زيادة × الوكيل التجريبي", "displayEn": "Ziyada × Demo Distributor"},
    )
    partner = Distributor(
        id=stable_id("distributor-partner"),
        kind="CONSIGNOR",
        legal_name_ar="مخزون الشريك",
        legal_name_en="Partner Stock",
        cr_number="1010000002",
        vat_number="300000000000004",
        branding={"displayAr": "زيادة × مخزون الشريك", "displayEn": "Ziyada × Partner Stock"},
    )
    session.add_all([operator, partner])
    session.flush()
    session.add(
        Agreement(
            distributor_id=partner.id,
            commission_bp=250,
            floor_note="Minimum bid and reserve stay at or above the consignor floor.",
            status="ACTIVE",
            accepted_at=NOW,
        )
    )
    session.add(AppSetting(id=1, clock_factor=1, demo_mode=True, templates={"outbid": "v1"}))

    users = {
        "operator": ("R-OPR", "مشغّل المزاد", "Auction operator", operator.id, "STAFF"),
        "pricing": ("R-PRC", "التسعير", "Pricing", operator.id, "STAFF"),
        "approver": ("R-APR", "المعتمد", "Approver", operator.id, "STAFF"),
        "finance": ("R-FIN", "المالية", "Finance", operator.id, "STAFF"),
        "fulfilment": ("R-OPS", "التسليم", "Fulfilment", operator.id, "STAFF"),
        "compliance": ("R-CMP", "الالتزام", "Compliance", operator.id, "STAFF"),
        "management": ("R-MGT", "الإدارة", "Management", operator.id, "STAFF"),
        "admin": ("R-ADM", "مدير المنصة", "Platform admin", operator.id, "STAFF"),
        "demo": ("R-DEMO", "عرض تجريبي", "Demo presenter", operator.id, "STAFF"),
        "consignor": ("R-CSG", "المُودِع", "Consignor", partner.id, "CONSIGNOR"),
    }
    user_ids = {}
    for key, (role, ar, en, dist, kind) in users.items():
        user = User(
            id=stable_id(f"user-{key}"),
            kind=kind,
            distributor_id=dist,
            email=f"{key}@demo.ziyada",
            display_name_ar=ar,
            display_name_en=en,
            password_hash=hash_password(PASSWORD),
            totp_secret=TOTP_SECRET,
            status="ACTIVE",
        )
        session.add(user)
        session.flush()
        session.add(UserRole(user_id=user.id, role=role))
        user_ids[key] = user.id

    sara = _bidder(session, "+966511110001", "سارة الدوسري", "Sara Al-Dosari", qualified=True, bidder_id=stable_id("bidder-sara"))
    omar = _bidder(session, "+966511110002", "عمر الحربي", "Omar Al-Harbi", qualified=True, bidder_id=stable_id("bidder-omar"))
    _bidder(session, "+966511110099", "شركة الأسطول التجريبي", "Demo Fleet Co", qualified=True, corporate=True, bidder_id=stable_id("bidder-fleet"))

    vehicles = {}
    for spec in CATALOGUE:
        code, brand_en, brand_ar, model_en, model_ar, trim_en, trim_ar, body, year, colour_en, colour_ar, days, list_sar, min_sar, reserve, lane, minutes, swatch = spec
        distributor_id = partner.id if lane == "B" else operator.id
        vehicle = _vehicle(
            distributor_id, lane, brand_en, brand_ar, model_en, model_ar, trim_en, trim_ar, body, year,
            colour_en, colour_ar, days, list_sar, swatch, floor=sar(min_sar) if lane == "B" else 0,
        )
        session.add(vehicle)
        session.flush()
        vehicles[code] = vehicle
        state = "OPEN"
        start = NOW - timedelta(minutes=30)
        end = NOW + timedelta(minutes=minutes)
        fmt = "TIMED_ASCENDING"
        audience = "RETAIL"
        if code == "ZY-SEAL-01":
            fmt = "SEALED"
            audience = "CORPORATE"
            state = "OPEN"
            end = NOW + timedelta(hours=5)
        if code in {"ZY-DEMO-04", "ZY-DEMO-09"}:
            state = "SCHEDULED"
            start = NOW + timedelta(hours=3)
            end = start + timedelta(hours=8)
        lot = Lot(
            code=code,
            vehicle_id=vehicle.id,
            format=fmt,
            audience=audience,
            state=state,
            minimum_bid=sar(min_sar),
            reserve_halalas=sar(reserve) if reserve else None,
            reserve_commitment=_commit(sar(reserve)) if reserve else "",
            reserve_set_by=user_ids["pricing"] if reserve else None,
            price=0,
            start_at=start,
            end_at=end,
            scheduled_end_at=end,
            hard_close_at=end + timedelta(minutes=30),
            security_required=sar(5_000),
            deposit_amount=deposit_halalas(sar(min_sar)),
            owner_user_id=user_ids["operator"],
            terms_frozen=True,
            terms_hash="terms-v1",
            published_at=start,
        )
        vehicle.status = "HELD"
        session.add(lot)

    draft_vehicle = _vehicle(
        operator.id, "A", "Geely", "جيلي", "Cityray", "سيتي راي", "Base", "أساسي", "Crossover", 2026,
        "Grey", "رمادي", 100, 79_000, "#667085",
    )
    session.add(draft_vehicle)
    session.flush()
    session.add(
        Lot(
            code="ZY-DRAFT-01",
            vehicle_id=draft_vehicle.id,
            state="DRAFT",
            minimum_bid=0,
            security_required=sar(5_000),
            owner_user_id=user_ids["operator"],
            terms_hash="terms-v1",
        )
    )
    draft_vehicle.status = "HELD"
    spare = _vehicle(operator.id, "A", "Hyundai", "هيونداي", "Creta", "كريتا", "Base", "أساسي", "SUV", 2026, "Red", "أحمر", 95, 84_000, "#B42318", salt="spare")
    spare.status = "AVAILABLE"
    session.add(spare)

    _history(session, operator.id, partner.id, user_ids, sara.id)
    session.flush()


def prune_refresh_tokens(session: Session) -> None:
    known = {row[0] for row in session.query(Bidder.id)} | {row[0] for row in session.query(User.id)}
    for row in session.query(RefreshToken).all():
        if row.principal_id not in known:
            session.delete(row)
    session.flush()


def _bidder(session: Session, mobile: str, name_ar: str, name_en: str, qualified: bool, corporate: bool = False, bidder_id: str | None = None) -> Bidder:
    bidder = Bidder(
        id=bidder_id or new_id(),
        type="CORPORATE" if corporate else "RETAIL",
        mobile=mobile,
        status="QUALIFIED" if qualified else "REGISTERED",
        full_name_ar=name_ar,
        full_name_en=name_en,
        locale="ar",
        city="Riyadh",
        terms_version="v1",
        privacy_version="v1",
        terms_accepted_at=NOW,
        auction_terms_version="v1" if qualified else "",
        identity_hash=f"seed-{mobile}",
        id_last4=mobile[-4:],
        dob="1992-04-12",
        nationality="SA",
    )
    session.add(bidder)
    session.flush()
    if qualified:
        post_ledger(
            session,
            [("CLEARING", "DR", sar(10_000)), (f"BIDDER_SECURITY:{bidder.id}", "CR", sar(10_000))],
            "payment",
            bidder.id,
            f"seed-security:{bidder.id}",
        )
        refresh_account(session, bidder)
    return bidder


def _vehicle(distributor_id, lane, brand_en, brand_ar, model_en, model_ar, trim_en, trim_ar, body, year, colour_en, colour_ar, days, list_sar, swatch, floor=0, salt="") -> Vehicle:
    stock = (NOW - timedelta(days=days)).date().isoformat()
    return Vehicle(
        vin=("ZD" + hashlib.sha256(f"{salt}|{brand_en}|{model_en}|{trim_en}|{year}|{days}|{list_sar}|{lane}".encode()).hexdigest().upper())[:17],
        distributor_id=distributor_id,
        lane=lane,
        brand_en=brand_en,
        brand_ar=brand_ar,
        model_en=model_en,
        model_ar=model_ar,
        trim_en=trim_en,
        trim_ar=trim_ar,
        body_type=body,
        model_year=year,
        colour_ext_en=colour_en,
        colour_ext_ar=colour_ar,
        colour_int_en="Black",
        colour_int_ar="أسود",
        options=["Rear camera", "Adaptive cruise", "Wireless CarPlay"],
        odometer_km=8 + (days % 40),
        stock_in_date=stock,
        list_price=sar(list_sar),
        cost_basis=sar(int(list_sar * 0.82)),
        floor_halalas=floor,
        warranty={"provider": "Demo warranty", "months": 60, "km": 100_000, "start": "REGISTRATION"},
        swatch=swatch,
        conformity_ref=f"SASO-{year}-{days}",
        customs_ref=f"CUST-{year}-{days}",
    )


def _commit(amount: int) -> str:
    import hashlib

    return hashlib.sha256(f"{amount}:ziyada-reserve".encode()).hexdigest()


def _history(session: Session, operator_id: str, partner_id: str, user_ids: dict, sara_id: str) -> None:
    rng = random.Random(17)
    brands = [
        ("Hyundai", "هيونداي", "Tucson", "توسان", "SUV", 0.06),
        ("Hyundai", "هيونداي", "Sonata", "سوناتا", "Sedan", 0.08),
        ("Hyundai", "هيونداي", "Santa Fe", "سانتا في", "SUV", 0.07),
        ("Renault", "رينو", "Koleos", "كوليوس", "SUV", 0.09),
        ("Renault", "رينو", "Duster", "داستر", "SUV", 0.11),
        ("Geely", "جيلي", "Monjaro", "مونجارو", "SUV", 0.06),
        ("Geely", "جيلي", "Coolray", "كولراي", "SUV", 0.12),
        ("Geely", "جيلي", "Preface", "بريفيس", "Sedan", 0.08),
        ("Geely", "جيلي", "Starray", "ستاراي", "SUV", 0.09),
        ("Renault", "رينو", "Arkana", "أركانا", "Crossover", 0.10),
        ("Hyundai", "هيونداي", "Elantra", "إلنترا", "Sedan", 0.07),
    ]
    for index in range(48):
        brand_en, brand_ar, model_en, model_ar, body, discount = brands[index % len(brands)]
        days = rng.randint(40, 170)
        list_sar = rng.choice([79_000, 89_000, 104_000, 118_000, 136_000, 149_000])
        hammer_sar = int(list_sar * rng.uniform(0.90, 0.98))
        sold_at = NOW - timedelta(days=rng.randint(3, 170))
        lane = "B" if index % 7 == 0 else "A"
        vehicle = _vehicle(
            partner_id if lane == "B" else operator_id,
            lane, brand_en, brand_ar, model_en, model_ar, "Base", "أساسي",
            body, 2025 if index % 3 else 2024, "White", "أبيض",
            days, list_sar, "#0B1F3A", salt=f"H{index}",
        )
        vehicle.status = "SOLD"
        session.add(vehicle)
        session.flush()
        lot = Lot(
            code=f"ZY-H-{index+1:03d}",
            vehicle_id=vehicle.id,
            state="SOLD",
            minimum_bid=sar(int(list_sar * 0.75)),
            reserve_halalas=sar(int(list_sar * (1 - discount))),
            price=sar(hammer_sar),
            leader_bidder_id=sara_id,
            bid_count=rng.randint(6, 28),
            unique_bidders=rng.randint(3, 9),
            close_outcome="AWARD",
            terms_frozen=True,
            terms_hash="terms-v1",
            security_required=sar(5_000),
            deposit_amount=sar(10_000),
            owner_user_id=user_ids["operator"],
            published_at=sold_at - timedelta(days=2),
            sold_at=sold_at,
            start_at=sold_at - timedelta(days=2),
            end_at=sold_at,
            scheduled_end_at=sold_at,
        )
        session.add(lot)
        session.flush()
        award = Award(
            lot_id=lot.id,
            bidder_id=sara_id,
            rank=1 if index % 11 else 2,
            price=sar(hammer_sar),
            deposit_amount=sar(10_000),
            security_applied=sar(5_000),
            offered_at=sold_at,
            deadline_at=sold_at + timedelta(hours=48),
            original_deadline_at=sold_at + timedelta(hours=48),
            state="ACCEPTED",
            decided_at=sold_at + timedelta(hours=5),
        )
        session.add(award)
        session.flush()
        built = build_price(sar(hammer_sar))
        order = Order(
            code=f"SO-H-{index+1:03d}",
            award_id=award.id,
            lot_id=lot.id,
            bidder_id=sara_id,
            selling_entity_id=vehicle.distributor_id,
            lane=lane,
            price_snapshot={**built, "listHalalas": vehicle.list_price, "baselineDiscount": discount, "daysInStock": days, "costBasis": vehicle.cost_basis},
            total_halalas=built["grandHalalas"],
            deposit_halalas=sar(10_000),
            balance_halalas=built["grandHalalas"] - sar(10_000),
            payment_mode="CASH",
            status="COMPLETED" if index % 5 else "OPEN",
            created_at=sold_at,
        )
        session.add(order)
        session.flush()
        for gate in GATES:
            done = order.status == "COMPLETED" or gate == "DEPOSIT"
            session.add(OrderGate(order_id=order.id, gate=gate, status="DONE" if done else "PENDING", data={}, done_at=sold_at if done else None))
    # one forfeited award so the rate is not zero
    session.flush()
