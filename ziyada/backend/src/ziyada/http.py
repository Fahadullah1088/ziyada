"""HTTP API. External systems (Nafath, cards, ZATCA, DMS) sit behind these mock adapters."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .auth import (
    Principal,
    buyer_token,
    check_totp,
    client_ip,
    current_totp,
    hash_password,
    identity_hash,
    issue_access,
    issue_refresh,
    optional_principal,
    require_principal,
    require_roles,
    rotate_refresh,
    sha256,
    staff_token,
    verify_password,
)
from .db import session_scope
from .domain.fees import build_price
from .domain.money import DomainError, deposit_halalas, money, sar
from .models import (
    Agreement,
    Approval,
    Award,
    Bidder,
    BidderAccount,
    Dispute,
    Distributor,
    IdempotencyKey,
    Invoice,
    Lot,
    NafathTxn,
    Notification,
    Order,
    OrderGate,
    OtpChallenge,
    Payment,
    Preapproval,
    ProxyMax,
    Refund,
    RelatedParty,
    Settlement,
    SettlementLine,
    Strike,
    Submission,
    User,
    UserRole,
    Vehicle,
    Watch,
    new_id,
    utcnow,
)
from .seed import TOTP_SECRET, prune_refresh_tokens, wipe
from .seed import seed as seed_db
from .support import audit, hours, notify, now, post_ledger, refresh_account, security_balance, settings
from .trade import (
    accept_deposit,
    lapse_award,
    my_state,
    place_bid,
    public_history,
    resolve_review,
    verify_bid_chain,
)

router = APIRouter(prefix="/api/v1")
RIYADH = ZoneInfo("Asia/Riyadh")
MOBILE = re.compile(r"^\+9665\d{8}$")
NATIONAL = re.compile(r"^\d{10}$")


def get_db():
    with session_scope() as session:
        yield session


def problem(code: str, status: int, **extra) -> None:
    raise DomainError(code, status, **extra)


class OtpIn(BaseModel):
    mobile: str
    termsAccepted: bool
    privacyAccepted: bool
    marketingConsent: bool = False


class OtpVerify(BaseModel):
    mobile: str
    code: str


class RefreshIn(BaseModel):
    refreshToken: str


class StaffLogin(BaseModel):
    email: str
    password: str
    totp: str


class NafathIn(BaseModel):
    nationalId: str


class MoneyIn(BaseModel):
    amountHalalas: str


class BidIn(BaseModel):
    kind: str
    amountHalalas: str
    confirmLargeJump: bool = False
    acceptTerms: bool = False


class CardIn(BaseModel):
    cardNumber: str = ""
    outcome: str = ""


class ProfileIn(BaseModel):
    locale: str | None = None
    city: str | None = None
    email: str | None = None
    paymentIntent: str | None = None


class DisputeIn(BaseModel):
    entityType: str
    entityId: str
    category: str
    description: str


class DecisionIn(BaseModel):
    decision: str
    reason: str = ""


class LotDraftIn(BaseModel):
    vehicleId: str
    format: str = "TIMED_ASCENDING"
    audience: str = "RETAIL"
    startAt: datetime | None = None
    endAt: datetime | None = None


class PricingIn(BaseModel):
    minimumBidHalalas: str
    reserveHalalas: str | None = None


class GateIn(BaseModel):
    status: str
    note: str = ""


class SubmitIn(BaseModel):
    vin: str
    brandEn: str
    brandAr: str = ""
    modelEn: str
    modelAr: str = ""
    modelYear: int
    trimEn: str = ""
    bodyType: str = "Sedan"
    colourEn: str = ""
    odometerKm: int = 10
    listPriceHalalas: str
    floorHalalas: str


class BotsIn(BaseModel):
    count: int = 1
    strategy: str = "AGGRESSIVE"
    ceilingHalalas: str | None = None


class ClockIn(BaseModel):
    factor: int = Field(ge=1, le=60)


class JumpIn(BaseModel):
    minutesRemaining: int = Field(ge=1, le=10)


def _buyer(session: Session, principal: Principal) -> Bidder:
    if principal.aud != "buyer":
        problem("FORBIDDEN", 403)
    bidder = session.get(Bidder, principal.id)
    if bidder is None:
        problem("UNAUTHENTICATED", 401)
    return bidder


def _amount(raw: str) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        problem("INVALID_AMOUNT", 400)
    if value <= 0:
        problem("INVALID_AMOUNT", 400)
    return value


def _idempotent(session: Session, principal_id: str, key: str | None, payload: dict) -> dict | None:
    if not key:
        problem("VALIDATION_FAILED", 400)
    digest = hashlib.sha256(repr(sorted(payload.items())).encode()).hexdigest()
    row = session.query(IdempotencyKey).filter_by(principal_id=principal_id, key=key).one_or_none()
    if row and row.request_hash != digest:
        problem("IDEMPOTENCY_MISMATCH", 409)
    if row and row.status == "COMPLETED":
        return row.response_body
    if row is None:
        session.add(IdempotencyKey(principal_id=principal_id, key=key, request_hash=digest, status="IN_PROGRESS"))
        session.flush()
    return None


def _idem_finish(session: Session, principal_id: str, key: str, body: dict, status: int = 200) -> dict:
    row = session.query(IdempotencyKey).filter_by(principal_id=principal_id, key=key).one()
    row.status = "COMPLETED"
    row.response_status = status
    row.response_body = body
    return body


def _spec(value: str, locale: str, arabic: dict[str, str]) -> str:
    if locale == "ar":
        return arabic.get(value, value)
    return value


def vehicle_public(vehicle: Vehicle, locale: str = "ar") -> dict:
    ar = locale == "ar"
    return {
        "id": vehicle.id,
        "vin": vehicle.vin,
        "lane": vehicle.lane,
        "laneLabel": "مخزون الوكيل" if vehicle.lane == "A" and ar else "Distributor stock" if vehicle.lane == "A" else "مخزون الشركاء" if ar else "Partner stock",
        "brand": vehicle.brand_ar if ar else vehicle.brand_en,
        "brandEn": vehicle.brand_en,
        "model": vehicle.model_ar if ar else vehicle.model_en,
        "modelEn": vehicle.model_en,
        "trim": vehicle.trim_ar if ar else vehicle.trim_en,
        "bodyType": vehicle.body_type,
        "modelYear": vehicle.model_year,
        "colour": vehicle.colour_ext_ar if ar else vehicle.colour_ext_en,
        "interior": vehicle.colour_int_ar if ar else vehicle.colour_int_en,
        "options": vehicle.options,
        "fuel": _spec(vehicle.fuel, locale, {"Petrol": "بنزين", "Diesel": "ديزل", "Hybrid": "هجين", "Electric": "كهرباء"}),
        "transmission": _spec(vehicle.transmission, locale, {"Automatic": "أوتوماتيك", "Manual": "عادي"}),
        "odometerKm": vehicle.odometer_km,
        "city": _spec(vehicle.city, locale, {"Riyadh": "الرياض"}),
        "yard": _spec(vehicle.yard, locale, {"Demo Yard": "ساحة العرض"}),
        "listPrice": money(vehicle.list_price),
        "warranty": vehicle.warranty,
        "daysInStock": _days(vehicle.stock_in_date),
        "swatch": vehicle.swatch,
        "rollover": vehicle.rollover_flag,
        "status": vehicle.status,
    }


def _days(stock: str) -> int:
    try:
        start = datetime.fromisoformat(stock).date()
    except ValueError:
        return 0
    return (datetime.now(timezone.utc).date() - start).days


def price_public(hammer: int) -> dict:
    built = build_price(hammer)
    return {
        "lines": [
            {"code": line["code"], "amount": money(line["amountHalalas"]), "vat": money(line["vatHalalas"])}
            for line in built["lines"]
        ],
        "grand": money(built["grandHalalas"]),
        "vat": money(built["vatHalalas"]),
        "hammer": money(built["hammerHalalas"]),
    }


def reserve_status(lot: Lot) -> str:
    if lot.reserve_halalas is None:
        return "NO_RESERVE"
    if lot.price >= lot.reserve_halalas and lot.leader_bidder_id:
        return "RESERVE_MET"
    return "RESERVE_NOT_MET"


def lot_public(session: Session, lot: Lot, locale: str = "ar") -> dict:
    vehicle = session.get(Vehicle, lot.vehicle_id)
    distributor = session.get(Distributor, vehicle.distributor_id)
    hidden = lot.format == "SEALED" and lot.state in {"SCHEDULED", "OPEN", "CLOSING"}
    hammer = lot.minimum_bid if lot.price == 0 else lot.price
    return {
        "id": lot.id,
        "code": lot.code,
        "state": lot.state,
        "format": lot.format,
        "audience": lot.audience,
        "vehicle": vehicle_public(vehicle, locale),
        "distributor": distributor.branding,
        "minimumBid": money(lot.minimum_bid),
        "currentPrice": None if hidden or lot.price == 0 else money(lot.price),
        "minNext": None if hidden else money(lot.minimum_bid if lot.price == 0 else lot.price + _inc(lot.price if lot.price else lot.minimum_bid)),
        "reserveStatus": "NO_RESERVE" if hidden else reserve_status(lot),
        "bidCount": lot.bid_count,
        "uniqueBidders": lot.unique_bidders,
        "startAt": _iso(lot.start_at),
        "endAt": _iso(lot.end_at),
        "hardCloseAt": _iso(lot.hard_close_at),
        "extensionCount": lot.extension_count,
        "extensionsFinal": bool(lot.end_at and lot.hard_close_at and lot.end_at >= lot.hard_close_at),
        "securityRequired": money(lot.security_required),
        "deposit": money(lot.deposit_amount),
        "depositWindowHours": lot.deposit_window_h,
        "cascadeDepth": lot.cascade_depth,
        "priceBuild": None if hidden else price_public(hammer if lot.price == 0 else lot.price),
        "termsVersion": "v1",
        "closeOutcome": lot.close_outcome,
    }


def _inc(price: int) -> int:
    from .domain.money import increment_halalas

    return increment_halalas(price if price else 0)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


@router.post("/auth/otp")
def request_otp(body: OtpIn, request: Request, session: Session = Depends(get_db), ip: str = Depends(client_ip)):
    if not MOBILE.match(body.mobile):
        problem("INVALID_MOBILE", 400)
    if not body.termsAccepted or not body.privacyAccepted:
        problem("VALIDATION_FAILED", 400)
    since = now() - timedelta(hours=1)
    if session.query(OtpChallenge).filter(OtpChallenge.mobile == body.mobile, OtpChallenge.created_at >= since).count() >= 5:
        problem("OTP_RATE_LIMITED", 429)
    if session.query(OtpChallenge).filter(OtpChallenge.ip == ip, OtpChallenge.created_at >= since).count() >= 10:
        problem("OTP_RATE_LIMITED", 429)
    code = f"{secrets.randbelow(1_000_000):06d}"
    session.add(
        OtpChallenge(
            mobile=body.mobile,
            code_hash=sha256(code),
            expires_at=now() + timedelta(minutes=5),
            ip=ip,
            terms_accepted=True,
            privacy_accepted=True,
            marketing_consent=body.marketingConsent,
        )
    )
    demo = settings(session).demo_mode
    return {"sent": True, "demoCode": code if demo else None, "resendAfterSeconds": 60}


@router.post("/auth/otp/verify")
def verify_otp(body: OtpVerify, session: Session = Depends(get_db)):
    row = (
        session.query(OtpChallenge)
        .filter_by(mobile=body.mobile, consumed=False)
        .order_by(OtpChallenge.created_at.desc())
        .first()
    )
    if row is None:
        problem("UNAUTHENTICATED", 401)
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if expires < now():
        problem("TOKEN_EXPIRED", 401)
    if row.attempts >= 5:
        problem("UNAUTHENTICATED", 401)
    if sha256(body.code) != row.code_hash:
        row.attempts += 1
        problem("UNAUTHENTICATED", 401)
    row.consumed = True
    bidder = session.query(Bidder).filter_by(mobile=body.mobile).one_or_none()
    if bidder is None:
        bidder = Bidder(
            mobile=body.mobile,
            status="REGISTERED",
            terms_version="v1",
            privacy_version="v1",
            terms_accepted_at=now(),
            marketing_consent=row.marketing_consent,
            locale="ar",
        )
        session.add(bidder)
        session.flush()
        audit(session, "bidder", bidder.id, "R-BUY", "bidder.registered", "bidder", bidder.id, after={"mobile": body.mobile})
    return buyer_token(session, bidder)


@router.post("/auth/refresh")
def refresh(body: RefreshIn, session: Session = Depends(get_db)):
    kind, principal_id, refresh_token = rotate_refresh(session, body.refreshToken)
    if kind == "bidder":
        bidder = session.get(Bidder, principal_id)
        if bidder is None:
            problem("UNAUTHENTICATED", 401)
        access = issue_access("bidder", bidder.id, "buyer", ["R-BUY"] if bidder.type == "RETAIL" else ["R-FLT"])
        return {"accessToken": access, "refreshToken": refresh_token, "status": bidder.status}
    user = session.get(User, principal_id)
    if user is None:
        problem("UNAUTHENTICATED", 401)
    roles = [item.role for item in user.roles]
    aud = "consignor" if user.kind == "CONSIGNOR" else "ops"
    access = issue_access(kind, user.id, aud, roles, {"distributorId": user.distributor_id})
    return {"accessToken": access, "refreshToken": refresh_token, "roles": roles}


@router.post("/auth/staff/login")
def staff_login(body: StaffLogin, session: Session = Depends(get_db)):
    user = session.query(User).filter_by(email=body.email.lower().strip()).one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        problem("UNAUTHENTICATED", 401)
    if not check_totp(user.totp_secret, body.totp):
        problem("UNAUTHENTICATED", 401)
    return staff_token(session, user)


@router.get("/auth/demo-totp")
def demo_totp(session: Session = Depends(get_db)):
    if not settings(session).demo_mode:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND"})
    return {"code": current_totp(TOTP_SECRET), "hint": "Demo staff password is in the README. This code changes every 30 seconds."}


@router.post("/identity/nafath")
def nafath_start(body: NafathIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    if not NATIONAL.match(body.nationalId):
        problem("INVALID_ID", 400)
    txn = NafathTxn(bidder_id=bidder.id, national_id=body.nationalId, random_number=f"{secrets.randbelow(90)+10}")
    session.add(txn)
    session.flush()
    return {"transactionId": txn.id, "randomNumber": txn.random_number, "status": "PENDING"}


@router.get("/identity/nafath/{txn_id}")
def nafath_poll(txn_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    txn = session.get(NafathTxn, txn_id)
    if txn is None or txn.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    created = txn.created_at if txn.created_at.tzinfo else txn.created_at.replace(tzinfo=timezone.utc)
    delay = settings(session).nafath_delay_s
    if txn.national_id.endswith("0000"):
        txn.status = "REJECTED"
    elif txn.national_id.endswith("9999") and now() < created + timedelta(minutes=3):
        txn.status = "PENDING"
    elif txn.national_id.endswith("9999"):
        txn.status = "EXPIRED"
    elif now() >= created + timedelta(seconds=delay):
        _complete_nafath(session, bidder, txn)
    return {"status": txn.status, "randomNumber": txn.random_number, "bidderStatus": bidder.status}


def _complete_nafath(session: Session, bidder: Bidder, txn: NafathTxn) -> None:
    if txn.status == "APPROVED":
        return
    dob = datetime(1994, 6, 15, tzinfo=timezone.utc)
    if txn.national_id.endswith("1111"):
        dob = datetime(now().year - 16, 1, 1, tzinfo=timezone.utc)
    if (now() - dob).days < 18 * 365:
        bidder.underage_reason = "UNDERAGE"
        bidder.status = "REGISTERED"
        txn.status = "REJECTED"
        return
    digest = identity_hash(txn.national_id)
    other = session.query(Bidder).filter(Bidder.identity_hash == digest, Bidder.id != bidder.id).one_or_none()
    if other:
        problem("IDENTITY_ALREADY_REGISTERED", 409)
    staff = session.query(User).filter_by(identity_hash=digest, status="ACTIVE").one_or_none()
    if staff:
        problem("STAFF_CANNOT_BID", 403)
    blocked = session.query(RelatedParty).filter_by(identity_hash=digest).one_or_none()
    bidder.identity_hash = digest
    bidder.id_last4 = txn.national_id[-4:]
    bidder.dob = dob.date().isoformat()
    bidder.nationality = "SA"
    bidder.full_name_ar = bidder.full_name_ar or "مزايد موثّق"
    bidder.full_name_en = bidder.full_name_en or "Verified bidder"
    txn.status = "APPROVED"
    if blocked:
        bidder.status = "BLOCKED"
        bidder.block_reason = "RELATED_PARTY"
        return
    bidder.status = "VERIFIED"
    if security_balance(session, bidder.id) > 0:
        bidder.auction_terms_version = bidder.auction_terms_version or "v1"
        bidder.status = "QUALIFIED"
    audit(session, "bidder", bidder.id, "R-BUY", "bidder.verified", "bidder", bidder.id)


@router.get("/me")
def me(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    if principal.aud == "buyer":
        bidder = _buyer(session, principal)
        account = refresh_account(session, bidder)
        return {
            "kind": "buyer",
            "id": bidder.id,
            "mobile": bidder.mobile,
            "status": bidder.status,
            "nameAr": bidder.full_name_ar,
            "nameEn": bidder.full_name_en,
            "locale": bidder.locale,
            "city": bidder.city,
            "email": bidder.email,
            "paymentIntent": bidder.payment_intent,
            "type": bidder.type,
            "security": money(account.security_balance),
            "locked": money(account.locked),
            "available": money(max(0, account.security_balance - account.locked)),
            "limit": money(account.limit_halalas),
            "exposure": money(account.exposure),
            "headroom": money(max(0, account.limit_halalas - account.exposure)),
        }
    user = session.get(User, principal.id)
    if user is None:
        problem("UNAUTHENTICATED", 401)
    return {
        "kind": user.kind.lower(),
        "id": user.id,
        "email": user.email,
        "nameAr": user.display_name_ar,
        "nameEn": user.display_name_en,
        "roles": principal.roles,
        "distributorId": user.distributor_id,
    }


@router.patch("/me")
def patch_me(body: ProfileIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    if body.locale in {"ar", "en"}:
        bidder.locale = body.locale
    if body.city is not None:
        bidder.city = body.city
    if body.email is not None:
        bidder.email = body.email
    if body.paymentIntent in {"CASH", "FINANCE"}:
        open_bid = session.query(Lot).filter(Lot.leader_bidder_id == bidder.id, Lot.state.in_(("OPEN", "CLOSING"))).first()
        if open_bid is None:
            bidder.payment_intent = body.paymentIntent
    return {"ok": True, "locale": bidder.locale, "paymentIntent": bidder.payment_intent}


@router.post("/me/auction-terms")
def accept_auction_terms(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    bidder.auction_terms_version = "v1"
    if bidder.status == "VERIFIED" and security_balance(session, bidder.id) > 0:
        bidder.status = "QUALIFIED"
    return {"status": bidder.status}


@router.get("/catalogue/lots")
def catalogue(
    request: Request,
    session: Session = Depends(get_db),
    brand: str | None = None,
    body: str | None = None,
    lane: str | None = None,
    state: str | None = None,
    q: str | None = None,
):
    locale = request.headers.get("accept-language", "ar")[:2]
    query = session.query(Lot).join(Vehicle, Vehicle.id == Lot.vehicle_id).filter(Lot.state != "DRAFT")
    if brand:
        query = query.filter(Vehicle.brand_en == brand)
    if body:
        query = query.filter(Vehicle.body_type == body)
    if lane:
        query = query.filter(Vehicle.lane == lane)
    if state:
        query = query.filter(Lot.state == state)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(Vehicle.model_en.ilike(like) | Vehicle.brand_en.ilike(like) | Lot.code.ilike(like))
    lots = query.order_by(Lot.end_at.asc()).limit(100).all()
    return {"items": [lot_public(session, lot, "ar" if locale not in {"en", "ar"} else locale) for lot in lots]}


@router.get("/catalogue/facets")
def facets(session: Session = Depends(get_db)):
    vehicles = session.query(Vehicle).all()
    return {
        "brands": sorted({v.brand_en for v in vehicles}),
        "bodies": sorted({v.body_type for v in vehicles}),
        "lanes": ["A", "B"],
    }


@router.get("/catalogue/lots/{code}")
def lot_detail(code: str, request: Request, principal: Principal | None = Depends(optional_principal), session: Session = Depends(get_db)):
    lot = session.query(Lot).filter_by(code=code).one_or_none()
    if lot is None or lot.state == "DRAFT":
        problem("LOT_NOT_FOUND", 404)
    locale = "en" if request.headers.get("accept-language", "ar").startswith("en") else "ar"
    bidder_id = principal.id if principal and principal.aud == "buyer" else None
    return {**lot_public(session, lot, locale), "history": public_history(session, lot), "me": my_state(session, lot, bidder_id)}


@router.post("/lots/{lot_id}/bids")
def bid(
    lot_id: str,
    body: BidIn,
    principal: Principal = Depends(require_principal),
    session: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    bidder = _buyer(session, principal)
    lot = session.get(Lot, lot_id)
    if lot is None:
        problem("LOT_NOT_FOUND", 404)
    payload = body.model_dump()
    cached = _idempotent(session, bidder.id, idempotency_key, payload)
    if cached:
        return cached
    result = place_bid(
        session,
        bidder,
        lot,
        body.kind,
        _amount(body.amountHalalas),
        request_id=idempotency_key,
        confirm_large_jump=body.confirmLargeJump,
        accept_terms=body.acceptTerms,
    )
    return _idem_finish(session, bidder.id, idempotency_key, result, 201)


@router.post("/lots/{lot_id}/watch")
def watch(lot_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    if session.get(Watch, {"lot_id": lot_id, "bidder_id": bidder.id}) is None:
        session.add(Watch(lot_id=lot_id, bidder_id=bidder.id))
    return {"watching": True}


@router.delete("/lots/{lot_id}/watch")
def unwatch(lot_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    row = session.get(Watch, {"lot_id": lot_id, "bidder_id": bidder.id})
    if row:
        session.delete(row)
    return {"watching": False}


@router.get("/my/bids")
def my_bids(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    lots = session.query(Lot).filter(Lot.state != "DRAFT").all()
    items = []
    for lot in lots:
        state = my_state(session, lot, bidder.id)
        if not state.get("myTopBid") and not state.get("awardId"):
            watched = session.get(Watch, {"lot_id": lot.id, "bidder_id": bidder.id})
            if not watched:
                continue
            relation = "watching"
        elif state.get("leading"):
            relation = "leading"
        elif state.get("awardState") == "ACCEPTED":
            relation = "won"
        elif state.get("awardState") in {"LAPSED", "DECLINED"}:
            relation = "lost"
        elif state.get("myTopBid"):
            relation = "outbid"
        else:
            relation = "watching"
        items.append({**lot_public(session, lot, bidder.locale), "relation": relation, "me": state})
    return {"items": items}


@router.get("/wallet")
def wallet(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    account = refresh_account(session, bidder)
    payments = session.query(Payment).filter_by(bidder_id=bidder.id).order_by(Payment.created_at.desc()).limit(20).all()
    refunds = session.query(Refund).filter_by(bidder_id=bidder.id).all()
    return {
        "security": money(account.security_balance),
        "locked": money(account.locked),
        "available": money(max(0, account.security_balance - account.locked)),
        "limit": money(account.limit_halalas),
        "exposure": money(account.exposure),
        "headroom": money(max(0, account.limit_halalas - account.exposure)),
        "status": bidder.status,
        "payments": [_payment(row) for row in payments],
        "refunds": [{"id": row.id, "amount": money(row.amount), "status": row.status, "reason": row.reason} for row in refunds],
    }


def _payment(row: Payment) -> dict:
    return {
        "id": row.id,
        "purpose": row.purpose,
        "amount": money(row.amount),
        "status": row.status,
        "last4": row.last4,
        "brand": row.brand,
    }


@router.post("/wallet/security-payments")
def security_payment(body: MoneyIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    if bidder.status not in {"VERIFIED", "QUALIFIED"}:
        problem("NOT_QUALIFIED", 403)
    amount = _amount(body.amountHalalas)
    if amount < sar(5_000) or amount > sar(500_000) or amount % sar(1_000):
        problem("INVALID_AMOUNT", 400)
    payment = Payment(
        purpose="SECURITY",
        bidder_id=bidder.id,
        amount=amount,
        status="INITIATED",
        gateway_payment_id=new_id(),
    )
    session.add(payment)
    session.flush()
    return {"paymentId": payment.id, "status": "INITIATED", "checkoutPath": f"/api/v1/mock-gateway/{payment.id}?next=/ar/wallet"}


@router.post("/wallet/withdrawals")
def withdraw(body: MoneyIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    account = refresh_account(session, bidder)
    amount = _amount(body.amountHalalas)
    available = account.security_balance - account.locked
    if amount > available:
        problem("INSUFFICIENT_SECURITY", 422)
    refund = Refund(
        bidder_id=bidder.id,
        amount=amount,
        reason="WITHDRAWAL",
        status="APPROVED" if amount <= sar(20_000) else "REQUESTED",
        requested_by=bidder.id,
    )
    session.add(refund)
    session.flush()
    if refund.status == "APPROVED":
        post_ledger(
            session,
            [(f"BIDDER_SECURITY:{bidder.id}", "DR", amount), ("CLEARING", "CR", amount)],
            "refund",
            refund.id,
            f"withdraw:{refund.id}",
        )
        refund.status = "COMPLETED"
        refund.completed_at = now()
        refresh_account(session, bidder)
    return {"id": refund.id, "status": refund.status, "amount": money(amount)}


@router.get("/wallet/payments/{payment_id}")
def payment_status(payment_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    payment = session.get(Payment, payment_id)
    if payment is None or payment.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    if payment.status == "PENDING" and payment.ready_at and _aware(payment.ready_at) <= now():
        _succeed_payment(session, payment)
    return _payment(payment)


def _safe_next(target: str) -> str:
    if target.startswith("/ar/") or target.startswith("/en/") or target in {"/ar", "/en"}:
        return target
    return "/ar/wallet"


@router.get("/mock-gateway/{payment_id}", response_class=HTMLResponse)
def mock_gateway(payment_id: str, next: str = "/ar/wallet", session: Session = Depends(get_db)):
    payment = session.get(Payment, payment_id)
    if payment is None:
        return HTMLResponse("Unknown payment", status_code=404)
    amount = payment.amount / 100
    return HTMLResponse(
        f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>بوابة الدفع التجريبية</title>
        <style>body{{font-family:sans-serif;background:#F6F7F9;color:#0B1F3A;display:grid;place-items:center;min-height:100vh}}
        form{{background:#fff;padding:24px;border-radius:12px;width:min(420px,92vw)}}button{{margin-top:12px;background:#0B1F3A;color:#fff;border:0;padding:12px 16px;border-radius:8px}}</style></head>
        <body><form method="post" action="/api/v1/mock-gateway/{payment.id}/submit">
        <input type="hidden" name="next" value="{_safe_next(next)}">
        <h1>دفع تجريبي</h1><p>لا تُرسل بيانات البطاقة إلى خوادم زيادة. هذه الصفحة تحاكي بوابة الدفع.</p>
        <p>المبلغ: {amount:,.2f} ر.س</p>
        <label>رقم البطاقة التجريبي<input name="cardNumber" inputmode="numeric" placeholder="4000 0000 0000 0002" style="width:100%;padding:8px"></label>
        <button type="submit">ادفع</button></form></body></html>"""
    )


@router.post("/mock-gateway/{payment_id}/submit")
async def mock_submit(payment_id: str, request: Request, session: Session = Depends(get_db)):
    form = await request.form()
    card = re.sub(r"\s+", "", str(form.get("cardNumber") or ""))
    payment = session.get(Payment, payment_id)
    if payment is None:
        problem("NOT_FOUND", 404)
    payment.last4 = card[-4:] if len(card) >= 4 else ""
    payment.brand = "mada" if card.startswith("5") else "visa"
    back = _safe_next(str(form.get("next") or "/ar/wallet"))
    if card.endswith("0002"):
        payment.status = "FAILED"
        page = _result_page("رُفضت البطاقة", False, back)
    elif card.endswith("0119"):
        payment.status = "PENDING"
        payment.ready_at = now() + timedelta(seconds=30)
        page = _result_page("جاري التأكيد. حدّث الصفحة بعد ٣٠ ثانية.", True, back)
    else:
        _succeed_payment(session, payment)
        page = _result_page("تم الدفع", True, back)
    return HTMLResponse(page)


def _result_page(message: str, ok: bool, back: str) -> str:
    colour = "#007A4D" if ok else "#B42318"
    return f"<!doctype html><html lang='ar' dir='rtl'><body style='font-family:sans-serif;display:grid;place-items:center;min-height:100vh;color:{colour}'><p>{message}</p><a href='{back}'>متابعة</a></body></html>"


def _succeed_payment(session: Session, payment: Payment) -> None:
    if payment.status == "SUCCEEDED":
        return
    payment.status = "SUCCEEDED"
    payment.authorised_at = now()
    bidder = session.get(Bidder, payment.bidder_id)
    if payment.purpose == "SECURITY":
        post_ledger(
            session,
            [("CLEARING", "DR", payment.amount), (f"BIDDER_SECURITY:{bidder.id}", "CR", payment.amount)],
            "payment",
            payment.id,
            f"security:{payment.gateway_payment_id}",
        )
        if not bidder.auction_terms_version:
            bidder.auction_terms_version = "v1"
        if bidder.status == "VERIFIED":
            bidder.status = "QUALIFIED"
        refresh_account(session, bidder)
        notify(session, "bidder", bidder.id, "security-posted", "تم إضافة ضمان المزايدة", "Bid security posted", "", "", "/wallet", bidder.locale)
    elif payment.purpose == "DEPOSIT":
        award = session.get(Award, payment.award_id)
        accept_deposit(session, award, payment.amount, payment.authorised_at)
    elif payment.purpose == "BALANCE":
        order = session.get(Order, payment.order_id)
        gate = session.get(OrderGate, {"order_id": order.id, "gate": "BALANCE"})
        gate.status = "DONE"
        gate.done_at = now()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


@router.get("/my/awards/{award_id}")
def award_detail(award_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    award = session.get(Award, award_id)
    if award is None or award.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    lot = session.get(Lot, award.lot_id)
    order = session.query(Order).filter_by(award_id=award.id).one_or_none()
    outstanding = award.deposit_amount - award.security_applied
    return {
        "id": award.id,
        "state": award.state,
        "rank": award.rank,
        "lot": lot_public(session, lot, bidder.locale),
        "price": money(award.price),
        "priceBuild": price_public(award.price),
        "deposit": money(award.deposit_amount),
        "securityApplied": money(award.security_applied),
        "payNow": money(max(0, outstanding)),
        "deadlineAt": _iso(award.deadline_at),
        "reason": award.reason,
        "orderId": order.id if order else None,
    }


@router.post("/my/awards/{award_id}/deposit-payments")
def pay_deposit(award_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    award = session.get(Award, award_id)
    if award is None or award.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    if award.state != "OFFERED":
        problem("AWARD_NOT_OFFERED", 409)
    outstanding = award.deposit_amount - award.security_applied
    if outstanding <= 0:
        accept_deposit(session, award, 0, now())
        return {"status": "SUCCEEDED"}
    payment = Payment(
        purpose="DEPOSIT",
        bidder_id=bidder.id,
        award_id=award.id,
        amount=outstanding,
        status="INITIATED",
        gateway_payment_id=new_id(),
    )
    session.add(payment)
    session.flush()
    return {"paymentId": payment.id, "checkoutPath": f"/api/v1/mock-gateway/{payment.id}?next=/ar/awards/{award.id}", "amount": money(outstanding)}


@router.post("/my/awards/{award_id}/decline")
def decline_award(award_id: str, body: DecisionIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    award = session.get(Award, award_id)
    if award is None or award.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    lapse_award(session, award, "DECLINED")
    return {"state": award.state}


@router.get("/my/orders")
def my_orders(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    orders = session.query(Order).filter_by(bidder_id=bidder.id).order_by(Order.created_at.desc()).all()
    return {
        "items": [
            {"id": order.id, "code": order.code, "status": order.status, "total": money(order.total_halalas), "lotId": order.lot_id}
            for order in orders
        ]
    }


@router.get("/my/awards")
def my_awards(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    awards = session.query(Award).filter_by(bidder_id=bidder.id).order_by(Award.offered_at.desc()).all()
    items = []
    for award in awards:
        lot = session.get(Lot, award.lot_id)
        items.append({"id": award.id, "state": award.state, "rank": award.rank, "price": money(award.price), "lotCode": lot.code if lot else "", "deadlineAt": _iso(award.deadline_at)})
    return {"items": items}


@router.get("/my/orders/{order_id}")
def order_detail(order_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    order = session.get(Order, order_id)
    if order is None or order.bidder_id != bidder.id:
        problem("NOT_FOUND", 404)
    gates = session.query(OrderGate).filter_by(order_id=order.id).all()
    invoice = session.query(Invoice).filter_by(order_id=order.id).one_or_none()
    return {
        "id": order.id,
        "code": order.code,
        "status": order.status,
        "total": money(order.total_halalas),
        "deposit": money(order.deposit_halalas),
        "balance": money(order.balance_halalas),
        "paymentMode": order.payment_mode,
        "gates": [{"gate": g.gate, "status": g.status, "doneAt": _iso(g.done_at)} for g in gates],
        "invoice": invoice.number if invoice else None,
        "invoicePdf": f"/api/v1/invoices/{invoice.id}/pdf" if invoice else None,
    }


@router.get("/invoices/{invoice_id}/pdf")
def invoice_pdf(invoice_id: str, session: Session = Depends(get_db)):
    invoice = session.get(Invoice, invoice_id)
    if invoice is None or not invoice.pdf_path:
        problem("NOT_FOUND", 404)
    return FileResponse(invoice.pdf_path, media_type="application/pdf", filename=f"{invoice.number}.pdf")


@router.get("/notifications")
def notifications(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    rows = (
        session.query(Notification)
        .filter_by(recipient_id=principal.id, channel="IN_APP")
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "key": row.template_key,
                "titleAr": row.title_ar,
                "titleEn": row.title_en,
                "bodyAr": row.body_ar,
                "bodyEn": row.body_en,
                "link": row.link,
                "read": row.read_at is not None,
                "at": _iso(row.created_at),
            }
            for row in rows
        ]
    }


@router.post("/notifications/{note_id}/read")
def read_note(note_id: str, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    row = session.get(Notification, note_id)
    if row and row.recipient_id == principal.id:
        row.read_at = now()
    return {"ok": True}


@router.post("/finance/preapprovals")
def preapprove(body: MoneyIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    bidder = _buyer(session, principal)
    amount = _amount(body.amountHalalas)
    status = "APPROVED" if amount <= sar(400_000) else "DECLINED"
    row = Preapproval(bidder_id=bidder.id, amount=amount, status=status)
    session.add(row)
    session.flush()
    if status == "APPROVED":
        bidder.payment_intent = "FINANCE"
    return {"id": row.id, "status": status, "amount": money(amount), "partner": row.partner}


@router.post("/disputes")
def open_dispute(body: DisputeIn, principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    if not body.description.strip() or not body.reason if False else not body.description.strip():
        problem("REASON_REQUIRED", 400)
    count = session.query(Dispute).count() + 1
    row = Dispute(
        code=f"DSP-{count:04d}",
        opened_by=principal.id,
        entity_type=body.entityType,
        entity_id=body.entityId,
        category=body.category,
        description=body.description.strip(),
    )
    session.add(row)
    session.flush()
    return {"id": row.id, "code": row.code, "status": row.status}


@router.get("/disputes")
def my_disputes(principal: Principal = Depends(require_principal), session: Session = Depends(get_db)):
    rows = session.query(Dispute).filter_by(opened_by=principal.id).all()
    return {"items": [_dispute(row) for row in rows]}


def _dispute(row: Dispute) -> dict:
    return {"id": row.id, "code": row.code, "status": row.status, "category": row.category, "description": row.description, "decision": row.decision}


# --- operations ---

def _staff(principal: Principal) -> Principal:
    if principal.aud not in {"ops", "consignor"}:
        problem("FORBIDDEN", 403)
    return principal


@router.get("/admin/dashboard")
def ops_dashboard(principal: Principal = Depends(require_roles("R-OPR", "R-APR", "R-OPS", "R-MGT", "R-ADM", "R-FIN", "R-PRC", "R-CMP")), session: Session = Depends(get_db)):
    lots = session.query(Lot).filter(Lot.state.in_(("OPEN", "CLOSING", "AWARDED", "CASCADING", "PENDING_REVIEW"))).all()
    stamp = now()
    stuck = [lot.code for lot in lots if lot.end_at and _aware(lot.end_at) < stamp - timedelta(seconds=60) and lot.state in {"OPEN", "CLOSING"}]
    return {
        "live": sum(1 for lot in lots if lot.state in {"OPEN", "CLOSING"}),
        "closingSoon": sum(1 for lot in lots if lot.end_at and _aware(lot.end_at) - stamp < timedelta(minutes=10) and lot.state in {"OPEN", "CLOSING"}),
        "awards": sum(1 for lot in lots if lot.state in {"AWARDED", "CASCADING"}),
        "review": sum(1 for lot in lots if lot.state == "PENDING_REVIEW"),
        "stuck": stuck,
        "lots": [_ops_lot(session, lot, principal) for lot in lots],
    }


def _ops_lot(session: Session, lot: Lot, principal: Principal) -> dict:
    data = lot_public(session, lot, "en")
    data["reserveSet"] = lot.reserve_halalas is not None
    data["minimumBidSet"] = lot.minimum_bid > 0
    if "R-PRC" in principal.roles:
        data["reserve"] = money(lot.reserve_halalas) if lot.reserve_halalas is not None else None
    proxies = session.query(ProxyMax).filter_by(lot_id=lot.id, status="ACTIVE").count()
    data["proxyActive"] = proxies
    return data


@router.get("/admin/vehicles")
def admin_vehicles(request: Request, principal: Principal = Depends(require_roles("R-OPR", "R-PRC", "R-ADM")), session: Session = Depends(get_db)):
    locale = "en" if request.headers.get("accept-language", "ar").startswith("en") else "ar"
    rows = session.query(Vehicle).order_by(Vehicle.stock_in_date.asc()).all()
    return {"items": [{**vehicle_public(row, locale), "eligibility": row.eligibility_flags, "distributorId": row.distributor_id} for row in rows]}


@router.post("/admin/lots")
def create_lot(body: LotDraftIn, principal: Principal = Depends(require_roles("R-OPR")), session: Session = Depends(get_db), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    cached = _idempotent(session, principal.id, idempotency_key, body.model_dump(mode="json"))
    if cached:
        return cached
    vehicle = session.get(Vehicle, body.vehicleId)
    if vehicle is None:
        problem("NOT_FOUND", 404)
    flags = _eligibility(vehicle)
    if flags:
        problem("PUBLICATION_GATE_FAILED", 422, checks=flags)
    existing = session.query(Lot).filter(Lot.vehicle_id == vehicle.id, Lot.state.notin_(("SOLD", "UNSOLD", "CANCELLED"))).first()
    if existing:
        problem("VIN_UNIQUE", 409)
    count = session.query(Lot).count() + 1
    lot = Lot(
        code=f"ZY-{now().year}-{count:05d}",
        vehicle_id=vehicle.id,
        format=body.format,
        audience=body.audience,
        state="DRAFT",
        start_at=body.startAt,
        end_at=body.endAt,
        scheduled_end_at=body.endAt,
        owner_user_id=principal.id,
        terms_hash="terms-v1",
        security_required=sar(5_000),
    )
    vehicle.status = "HELD"
    session.add(lot)
    session.flush()
    audit(session, "staff", principal.id, "R-OPR", "lot.created", "lot", lot.id)
    return _idem_finish(session, principal.id, idempotency_key, {"id": lot.id, "code": lot.code, "state": lot.state}, 201)


def _eligibility(vehicle: Vehicle) -> list[str]:
    flags = []
    if vehicle.odometer_km > 100:
        flags.append("NOT_NEW")
    if vehicle.status in {"SOLD", "WITHDRAWN", "UNAVAILABLE"}:
        flags.append("UNAVAILABLE")
    missing = []
    for label, value in (("warranty", vehicle.warranty), ("conformity", vehicle.conformity_ref), ("customs", vehicle.customs_ref)):
        if not value:
            missing.append(label)
    if missing:
        flags.append("PACK_INCOMPLETE")
    vehicle.eligibility_flags = flags
    return flags


@router.get("/admin/lots/{lot_id}/publication-check")
def publication_check(lot_id: str, principal: Principal = Depends(require_roles("R-OPR", "R-APR", "R-PRC")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    return {"ok": not _gate(session, lot, principal), "checks": _gate(session, lot, principal)}


def _gate(session: Session, lot: Lot, principal: Principal) -> list[dict]:
    vehicle = session.get(Vehicle, lot.vehicle_id)
    checks = []

    def fail(code: str):
        checks.append({"code": code, "ok": False})

    if _eligibility(vehicle):
        fail("VEHICLE_ELIGIBLE")
    warranty = vehicle.warranty or {}
    if not all([vehicle.vin, vehicle.brand_en, vehicle.model_en, vehicle.model_year, vehicle.trim_en, vehicle.colour_ext_en, warranty.get("start")]):
        fail("PACK_COMPLETE")
    if lot.minimum_bid <= 0:
        fail("MIN_BID_SET")
    if lot.reserve_halalas is not None and lot.reserve_halalas < lot.minimum_bid:
        fail("RESERVE_VALID")
    if vehicle.lane == "B" and lot.minimum_bid and lot.minimum_bid < vehicle.floor_halalas:
        fail("CONSIGNMENT_VALID")
    if lot.start_at is None or lot.end_at is None:
        fail("SCHEDULE_VALID")
    else:
        start = _aware(lot.start_at)
        end = _aware(lot.end_at)
        duration = (end - start).total_seconds()
        hour = end.astimezone(RIYADH).hour
        if duration < 3600 or duration > 14 * 86400 or not (10 <= hour < 22):
            fail("SCHEDULE_VALID")
    if not lot.owner_user_id:
        fail("OWNER_SET")
    if lot.reserve_set_by and lot.reserve_set_by == principal.id and "R-OPR" in principal.roles:
        fail("SOD_OK")
    return checks


@router.post("/admin/lots/{lot_id}/publish")
def publish(lot_id: str, principal: Principal = Depends(require_roles("R-OPR")), session: Session = Depends(get_db), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    cached = _idempotent(session, principal.id, idempotency_key, {"lot": lot_id})
    if cached:
        return cached
    lot = session.get(Lot, lot_id)
    if lot.state != "DRAFT":
        problem("TERMS_LOCKED", 409)
    checks = _gate(session, lot, principal)
    if checks:
        problem("PUBLICATION_GATE_FAILED", 422, checks=checks)
    if not lot.deposit_amount:
        lot.deposit_amount = deposit_halalas(lot.minimum_bid)
    approval = Approval(
        type="PUBLISH",
        entity_type="lot",
        entity_id=lot.id,
        payload={"code": lot.code},
        requested_by=principal.id,
        approver_role="R-APR",
        reason="Publish lot",
    )
    session.add(approval)
    session.flush()
    audit(session, "staff", principal.id, "R-OPR", "lot.publish_requested", "lot", lot.id)
    return _idem_finish(session, principal.id, idempotency_key, {"approvalId": approval.id, "status": "PENDING"})


@router.put("/admin/lots/{lot_id}/pricing")
def set_pricing(lot_id: str, body: PricingIn, principal: Principal = Depends(require_roles("R-PRC")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    if lot.state != "DRAFT":
        problem("TERMS_LOCKED", 409)
    minimum = _amount(body.minimumBidHalalas)
    vehicle = session.get(Vehicle, lot.vehicle_id)
    if vehicle.lane == "B" and minimum < vehicle.floor_halalas:
        problem("BELOW_CONSIGNOR_FLOOR", 422)
    reserve = _amount(body.reserveHalalas) if body.reserveHalalas else None
    if reserve is not None and reserve < minimum:
        problem("RESERVE_BELOW_MINIMUM", 422)
    lot.minimum_bid = minimum
    lot.reserve_halalas = reserve
    lot.reserve_set_by = principal.id
    lot.reserve_commitment = hashlib.sha256(f"{reserve}:ziyada-reserve".encode()).hexdigest() if reserve else ""
    lot.deposit_amount = deposit_halalas(minimum)
    audit(session, "staff", principal.id, "R-PRC", "lot.priced", "lot", lot.id, after={"minimum": minimum, "reserveSet": reserve is not None})
    return {"minimumBid": money(minimum), "reserveSet": reserve is not None, "deposit": money(lot.deposit_amount)}


@router.get("/admin/approvals")
def approvals(principal: Principal = Depends(require_roles("R-APR", "R-ADM", "R-OPR")), session: Session = Depends(get_db)):
    rows = session.query(Approval).order_by(Approval.created_at.desc()).limit(50).all()
    return {"items": [_approval(row) for row in rows]}


def _approval(row: Approval) -> dict:
    return {
        "id": row.id,
        "type": row.type,
        "entityId": row.entity_id,
        "status": row.status,
        "requestedBy": row.requested_by,
        "reason": row.reason,
        "payload": row.payload,
    }


@router.post("/admin/approvals/{approval_id}/decide")
def decide(approval_id: str, body: DecisionIn, principal: Principal = Depends(require_roles("R-APR")), session: Session = Depends(get_db)):
    row = session.get(Approval, approval_id)
    if row is None:
        problem("NOT_FOUND", 404)
    if row.requested_by == principal.id:
        problem("SOD_VIOLATION", 403)
    if row.status != "PENDING":
        problem("VERSION_CONFLICT", 409)
    if not body.reason.strip():
        problem("REASON_REQUIRED", 400)
    row.status = "APPROVED" if body.decision == "APPROVE" else "REJECTED"
    row.decided_by = principal.id
    row.decision_reason = body.reason.strip()
    row.decided_at = now()
    if row.status == "APPROVED" and row.type == "PUBLISH":
        lot = session.get(Lot, row.entity_id)
        lot.state = "SCHEDULED"
        lot.terms_frozen = True
        lot.published_at = now()
        if lot.end_at and lot.scheduled_end_at is None:
            lot.scheduled_end_at = lot.end_at
        if lot.end_at and lot.hard_close_at is None:
            lot.hard_close_at = _aware(lot.end_at) + timedelta(seconds=lot.max_extension_s)
    if row.status == "APPROVED" and row.type == "CANCEL":
        lot = session.get(Lot, row.entity_id)
        lot.state = "CANCELLED"
        lot.cancel_reason = row.payload.get("reason", "")
        vehicle = session.get(Vehicle, lot.vehicle_id)
        if vehicle and lot.cancel_reason not in {"SOLD_ELSEWHERE", "LEGAL_HOLD"}:
            vehicle.status = "AVAILABLE"
    if row.status == "APPROVED" and row.type == "REVIEW":
        lot = session.get(Lot, row.entity_id)
        resolve_review(session, lot, row.payload.get("decision", "ACCEPT_TOP_BID"), row.payload.get("counter"))
    audit(session, "staff", principal.id, "R-APR", "approval.decided", "approval", row.id, after={"status": row.status})
    return _approval(row)


@router.post("/admin/lots/{lot_id}/cancel")
def cancel_lot(lot_id: str, body: DecisionIn, principal: Principal = Depends(require_roles("R-OPR", "R-OPS")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    if lot.state not in {"SCHEDULED", "OPEN", "CLOSING"}:
        problem("LOT_NOT_OPEN", 409)
    if not body.reason.strip():
        problem("REASON_REQUIRED", 400)
    approval = Approval(
        type="CANCEL",
        entity_type="lot",
        entity_id=lot.id,
        payload={"reason": body.decision or body.reason},
        requested_by=principal.id,
        approver_role="R-APR",
        reason=body.reason,
    )
    session.add(approval)
    session.flush()
    return {"approvalId": approval.id, "status": "PENDING"}


@router.post("/admin/lots/{lot_id}/review")
def review_lot(lot_id: str, body: DecisionIn, principal: Principal = Depends(require_roles("R-PRC", "R-OPR")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    approval = Approval(
        type="REVIEW",
        entity_type="lot",
        entity_id=lot.id,
        payload={"decision": body.decision},
        requested_by=principal.id,
        approver_role="R-APR",
        reason=body.reason or body.decision,
    )
    session.add(approval)
    session.flush()
    return {"approvalId": approval.id}


@router.get("/admin/awards")
def admin_awards(principal: Principal = Depends(require_roles("R-OPR", "R-APR", "R-FIN", "R-DEMO")), session: Session = Depends(get_db)):
    awards = session.query(Award).order_by(Award.offered_at.desc()).limit(100).all()
    items = []
    for award in awards:
        lot = session.get(Lot, award.lot_id)
        bidder = session.get(Bidder, award.bidder_id)
        items.append(
            {
                "id": award.id,
                "lotCode": lot.code,
                "state": award.state,
                "rank": award.rank,
                "price": money(award.price),
                "deadlineAt": _iso(award.deadline_at),
                "bidderHandle": bidder.id_last4 if bidder else "",
                "lotState": lot.state,
            }
        )
    return {"items": items}


@router.get("/admin/bidders")
def admin_bidders(principal: Principal = Depends(require_roles("R-OPR", "R-CMP", "R-ADM")), session: Session = Depends(get_db)):
    rows = session.query(Bidder).filter_by(is_bot=False).all()
    items = []
    for bidder in rows:
        account = refresh_account(session, bidder)
        strikes = session.query(Strike).filter_by(bidder_id=bidder.id).count()
        items.append(
            {
                "id": bidder.id,
                "name": bidder.full_name_en or bidder.mobile,
                "status": bidder.status,
                "mobile": bidder.mobile,
                "limit": money(account.limit_halalas),
                "security": money(account.security_balance),
                "strikes": strikes,
                "blockReason": bidder.block_reason,
            }
        )
    return {"items": items}


@router.post("/admin/bidders/{bidder_id}/suspend")
def suspend(bidder_id: str, body: DecisionIn, principal: Principal = Depends(require_roles("R-ADM", "R-APR")), session: Session = Depends(get_db)):
    bidder = session.get(Bidder, bidder_id)
    bidder.status = "SUSPENDED" if body.decision != "UNSUSPEND" else "QUALIFIED"
    bidder.block_reason = body.reason
    audit(session, "staff", principal.id, principal.roles[0], "bidder.suspend", "bidder", bidder.id, reason=body.reason)
    return {"status": bidder.status}


@router.post("/admin/related-parties")
def block_party(body: NafathIn, principal: Principal = Depends(require_roles("R-ADM")), session: Session = Depends(get_db)):
    digest = identity_hash(body.nationalId)
    session.add(RelatedParty(identity_hash=digest, reason="staff import"))
    bidder = session.query(Bidder).filter_by(identity_hash=digest).one_or_none()
    if bidder:
        bidder.status = "BLOCKED"
        bidder.block_reason = "RELATED_PARTY"
    return {"blocked": bidder.id if bidder else None}


@router.get("/admin/orders")
def admin_orders(principal: Principal = Depends(require_roles("R-OPS", "R-FIN", "R-OPR")), session: Session = Depends(get_db)):
    orders = session.query(Order).order_by(Order.created_at.desc()).limit(80).all()
    return {"items": [_order_admin(session, order) for order in orders]}


def _order_admin(session: Session, order: Order) -> dict:
    gates = session.query(OrderGate).filter_by(order_id=order.id).all()
    lot = session.get(Lot, order.lot_id)
    return {
        "id": order.id,
        "code": order.code,
        "lotCode": lot.code if lot else "",
        "status": order.status,
        "total": money(order.total_halalas),
        "lane": order.lane,
        "gates": [{"gate": g.gate, "status": g.status} for g in gates],
    }


@router.post("/admin/orders/{order_id}/gates/{gate}")
def set_gate(order_id: str, gate: str, body: GateIn, principal: Principal = Depends(require_roles("R-OPS")), session: Session = Depends(get_db)):
    row = session.get(OrderGate, {"order_id": order_id, "gate": gate})
    if row is None:
        problem("NOT_FOUND", 404)
    row.status = body.status
    row.done_by = principal.id
    row.done_at = now() if body.status == "DONE" else None
    row.data = {"note": body.note}
    order = session.get(Order, order_id)
    gates = session.query(OrderGate).filter_by(order_id=order.id).all()
    if all(item.status == "DONE" for item in gates):
        order.status = "COMPLETED"
    return {"status": row.status, "orderStatus": order.status}


@router.get("/admin/disputes")
def admin_disputes(principal: Principal = Depends(require_roles("R-APR", "R-CMP")), session: Session = Depends(get_db)):
    return {"items": [_dispute(row) for row in session.query(Dispute).all()]}


@router.post("/admin/disputes/{dispute_id}/decision")
def decide_dispute(dispute_id: str, body: DecisionIn, principal: Principal = Depends(require_roles("R-APR")), session: Session = Depends(get_db)):
    row = session.get(Dispute, dispute_id)
    row.status = "RESOLVED"
    row.decision = body.reason or body.decision
    row.reviewer_id = principal.id
    row.decided_at = now()
    return _dispute(row)


@router.get("/admin/audit-events")
def audit_events(principal: Principal = Depends(require_roles("R-CMP", "R-ADM", "R-APR")), session: Session = Depends(get_db)):
    from .models import AuditEvent

    rows = session.query(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(100).all()
    return {
        "items": [
            {"id": row.id, "at": _iso(row.occurred_at), "action": row.action, "actorId": row.actor_id, "entityId": row.entity_id, "hash": row.hash, "reason": row.reason}
            for row in rows
        ]
    }


@router.get("/admin/lots/{lot_id}/ledger")
def ledger(lot_id: str, principal: Principal = Depends(require_roles("R-CMP", "R-OPR", "R-APR")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    return {"chain": verify_bid_chain(session, lot), "history": public_history(session, lot, 200)}


@router.get("/admin/reports/kpis")
def kpis(principal: Principal = Depends(require_roles("R-MGT", "R-PRC", "R-ADM")), session: Session = Depends(get_db)):
    return _kpis(session)


def _kpis(session: Session) -> dict:
    sold = session.query(Lot).filter(Lot.state == "SOLD").all()
    closed = session.query(Lot).filter(Lot.state.in_(("SOLD", "UNSOLD", "AWARDED", "CASCADING", "PENDING_REVIEW"))).all()
    hammer = 0
    list_sum = 0
    baseline = 0
    floorplan = 0
    days = []
    by_brand: dict[str, dict] = {}
    for lot in sold:
        vehicle = session.get(Vehicle, lot.vehicle_id)
        order = session.query(Order).filter_by(lot_id=lot.id).first()
        snapshot = order.price_snapshot if order else {}
        discount = snapshot.get("baselineDiscount", 0.08)
        base = int(vehicle.list_price * (1 - discount))
        hammer += lot.price
        list_sum += vehicle.list_price
        baseline += base
        stock_days = snapshot.get("daysInStock") or _days(vehicle.stock_in_date)
        days.append(stock_days)
        saved_days = max(0, 150 - int(stock_days))
        if vehicle.lane == "A":
            floorplan += int(vehicle.cost_basis * 7 * saved_days / 365 / 100)
        brand = vehicle.brand_en
        bucket = by_brand.setdefault(brand, {"list": 0, "baseline": 0, "realised": 0, "count": 0})
        bucket["list"] += vehicle.list_price
        bucket["baseline"] += base
        bucket["realised"] += lot.price
        bucket["count"] += 1
    awards = session.query(Award).filter_by(rank=1).count()
    lapses = session.query(Award).filter_by(rank=1, state="LAPSED").count()
    bidders = [lot.unique_bidders for lot in closed if lot.unique_bidders]
    return {
        "demoData": True,
        "sold": len(sold),
        "closed": len(closed),
        "realisedVsList": (hammer / list_sum) if list_sum else 0,
        "upliftVsBaseline": ((hammer - baseline) / baseline) if baseline else 0,
        "upliftPerCar": money(int((hammer - baseline) / len(sold))) if sold else money(0),
        "sellThroughFinal": (len(sold) / len(closed)) if closed else 0,
        "floorplanSaved": money(floorplan),
        "medianDays": sorted(days)[len(days) // 2] if days else 0,
        "biddersPerLot": (sum(bidders) / len(bidders)) if bidders else 0,
        "forfeitureRate": (lapses / awards) if awards else 0,
        "forfeitureCount": lapses,
        "brands": [
            {"brand": name, "list": money(v["list"]), "baseline": money(v["baseline"]), "realised": money(v["realised"])}
            for name, v in by_brand.items()
        ],
    }


@router.get("/admin/settings")
def get_settings(principal: Principal = Depends(require_roles("R-ADM", "R-PRC", "R-OPR")), session: Session = Depends(get_db)):
    row = settings(session)
    from .domain.money import DEFAULT_LADDER_SAR

    return {
        "terms": row.platform_terms_version,
        "privacy": row.privacy_version,
        "auctionTerms": row.auction_terms_version,
        "ladder": [{"from": start, "to": end, "increment": step} for start, end, step in DEFAULT_LADDER_SAR],
        "premiumBp": 150,
        "docFee": money(sar(1_200)),
        "vatBp": 1500,
        "securityRequired": money(sar(5_000)),
        "softCloseSeconds": 120,
        "templates": row.templates,
    }


@router.get("/consignor/dashboard")
def consignor_home(principal: Principal = Depends(require_roles("R-CSG")), session: Session = Depends(get_db)):
    user = session.get(User, principal.id)
    vehicles = session.query(Vehicle).filter_by(distributor_id=user.distributor_id).all()
    lots = []
    for vehicle in vehicles:
        lot = session.query(Lot).filter_by(vehicle_id=vehicle.id).order_by(Lot.created_at.desc()).first()
        if lot:
            public = lot_public(session, lot, "ar")
            public.pop("history", None)
            lots.append(public)
    agreement = session.query(Agreement).filter_by(distributor_id=user.distributor_id).first()
    return {
        "distributorId": user.distributor_id,
        "units": len(vehicles),
        "lots": lots,
        "agreement": {"commissionBp": agreement.commission_bp, "status": agreement.status} if agreement else None,
    }


@router.post("/consignor/submissions")
def submit_unit(body: SubmitIn, principal: Principal = Depends(require_roles("R-CSG")), session: Session = Depends(get_db)):
    user = session.get(User, principal.id)
    codes = []
    if len(body.vin) != 17:
        codes.append("INVALID_VIN")
    if body.odometerKm > 100:
        codes.append("NOT_NEW")
    status = "REJECTED" if codes else "QUALIFIED"
    row = Submission(distributor_id=user.distributor_id, vin=body.vin, payload=body.model_dump(), source="FORM", status=status, rejection_codes=codes)
    session.add(row)
    if status == "QUALIFIED":
        vehicle = Vehicle(
            vin=body.vin,
            distributor_id=user.distributor_id,
            lane="B",
            brand_en=body.brandEn,
            brand_ar=body.brandAr or body.brandEn,
            model_en=body.modelEn,
            model_ar=body.modelAr or body.modelEn,
            trim_en=body.trimEn,
            body_type=body.bodyType,
            model_year=body.modelYear,
            colour_ext_en=body.colourEn,
            odometer_km=body.odometerKm,
            stock_in_date=now().date().isoformat(),
            list_price=_amount(body.listPriceHalalas),
            floor_halalas=_amount(body.floorHalalas),
            warranty={"provider": "Consignor", "months": 36, "km": 100000, "start": "REGISTRATION"},
            swatch="#6941C6",
        )
        session.add(vehicle)
    session.flush()
    return {"id": row.id, "status": status, "rejectionCodes": codes}


@router.post("/consignor/submissions/csv")
async def submit_csv(request: Request, principal: Principal = Depends(require_roles("R-CSG")), session: Session = Depends(get_db)):
    raw = (await request.body()).decode()
    reader = csv.DictReader(io.StringIO(raw))
    results = []
    for line in reader:
        try:
            body = SubmitIn(
                vin=line["vin"],
                brandEn=line["brandEn"],
                modelEn=line["modelEn"],
                modelYear=int(line["modelYear"]),
                listPriceHalalas=line["listPriceHalalas"],
                floorHalalas=line["floorHalalas"],
                odometerKm=int(line.get("odometerKm") or 10),
            )
        except Exception:
            results.append({"vin": line.get("vin", ""), "status": "REJECTED", "rejectionCodes": ["INVALID_CSV"]})
            continue
        results.append(submit_unit(body, principal, session))
    return {"items": results}


@router.post("/consignor/settlements")
def draft_settlement(principal: Principal = Depends(require_roles("R-CSG", "R-FIN")), session: Session = Depends(get_db)):
    user = session.get(User, principal.id)
    distributor_id = user.distributor_id
    orders = session.query(Order).filter_by(selling_entity_id=distributor_id, lane="B", status="COMPLETED").all()
    settlement = Settlement(
        distributor_id=distributor_id,
        period_from=(now() - timedelta(days=30)).date().isoformat(),
        period_to=now().date().isoformat(),
        status="PENDING_APPROVAL",
        created_by=principal.id,
    )
    session.add(settlement)
    session.flush()
    gross = 0
    commission = 0
    for order in orders:
        if session.query(SettlementLine).filter_by(order_id=order.id).first():
            continue
        cut = order.total_halalas * 250 // 10_000
        line_net = order.price_snapshot.get("hammerHalalas", 0) - cut
        session.add(SettlementLine(settlement_id=settlement.id, order_id=order.id, hammer=order.price_snapshot.get("hammerHalalas", 0), commission=cut, net=line_net))
        gross += order.price_snapshot.get("hammerHalalas", 0)
        commission += cut
    settlement.gross = gross
    settlement.commission = commission
    settlement.net_payable = gross - commission
    return {"id": settlement.id, "gross": money(gross), "commission": money(commission), "net": money(settlement.net_payable), "status": settlement.status}


@router.get("/reports/kpis")
def public_kpis_alias(principal: Principal = Depends(require_roles("R-MGT", "R-PRC")), session: Session = Depends(get_db)):
    return _kpis(session)


# --- demo ---

@router.post("/demo/reset")
def demo_reset(principal: Principal = Depends(require_roles("R-DEMO", "R-ADM")), session: Session = Depends(get_db)):
    if not settings(session).demo_mode:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND"})
    wipe(session)
    seed_db(session)
    prune_refresh_tokens(session)
    return {"ok": True, "scenario": "pitch-default"}


@router.post("/demo/personas/{persona}/session")
def persona_session(persona: str, session: Session = Depends(get_db)):
    if not settings(session).demo_mode:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND"})
    buyers = {"sara": "+966511110001", "omar": "+966511110002", "fleet": "+966511110099"}
    if persona in buyers:
        bidder = session.query(Bidder).filter_by(mobile=buyers[persona]).one()
        return buyer_token(session, bidder)
    user = session.query(User).filter_by(email=f"{persona}@demo.ziyada").one_or_none()
    if user is None:
        problem("NOT_FOUND", 404)
    return staff_token(session, user)


@router.post("/demo/lots/{lot_id}/bots")
def spawn_bots(lot_id: str, body: BotsIn, principal: Principal = Depends(require_roles("R-DEMO")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    vehicle = session.get(Vehicle, lot.vehicle_id)
    ceiling = _amount(body.ceilingHalalas) if body.ceilingHalalas else vehicle.list_price
    created = []
    for index in range(body.count):
        bidder = Bidder(
            mobile=f"+96658{secrets.randbelow(10**7):07d}",
            status="QUALIFIED",
            full_name_en=f"Bot {body.strategy} {index+1}",
            full_name_ar=f"بوت {index+1}",
            is_bot=True,
            bot_strategy=body.strategy,
            bot_lot_id=lot.id,
            bot_ceiling=ceiling - index * sar(2_000),
            bot_active=True,
            auction_terms_version="v1",
            terms_version="v1",
            privacy_version="v1",
            terms_accepted_at=now(),
            identity_hash=f"bot-{new_id()}",
        )
        session.add(bidder)
        session.flush()
        post_ledger(
            session,
            [("CLEARING", "DR", sar(50_000)), (f"BIDDER_SECURITY:{bidder.id}", "CR", sar(50_000))],
            "payment",
            bidder.id,
            f"bot-security:{bidder.id}",
        )
        refresh_account(session, bidder)
        created.append(bidder.id)
    return {"bots": created}


@router.delete("/demo/lots/{lot_id}/bots")
def stop_bots(lot_id: str, principal: Principal = Depends(require_roles("R-DEMO")), session: Session = Depends(get_db)):
    session.query(Bidder).filter_by(bot_lot_id=lot_id, is_bot=True).update({"bot_active": False})
    return {"ok": True}


@router.put("/demo/clock")
def demo_clock(body: ClockIn, principal: Principal = Depends(require_roles("R-DEMO")), session: Session = Depends(get_db)):
    row = settings(session)
    old = row.clock_factor or 1
    new = body.factor
    if old != new:
        stamp = now()
        for lot in session.query(Lot).filter(Lot.state.in_(("OPEN", "CLOSING", "SCHEDULED"))).all():
            if lot.end_at:
                lot.end_at = _rescale(_aware(lot.end_at), stamp, old, new)
            if lot.hard_close_at:
                lot.hard_close_at = _rescale(_aware(lot.hard_close_at), stamp, old, new)
        for award in session.query(Award).filter_by(state="OFFERED").all():
            award.deadline_at = _rescale(_aware(award.deadline_at), stamp, old, new)
        row.clock_factor = new
    return {"factor": row.clock_factor}


def _rescale(moment: datetime, stamp: datetime, old: int, new: int) -> datetime:
    if moment <= stamp:
        return moment
    remaining = moment - stamp
    return stamp + remaining * old / new


@router.post("/demo/lots/{lot_id}/jump")
def jump(lot_id: str, body: JumpIn, principal: Principal = Depends(require_roles("R-DEMO")), session: Session = Depends(get_db)):
    lot = session.get(Lot, lot_id)
    lot.end_at = now() + timedelta(minutes=body.minutesRemaining)
    if lot.hard_close_at and _aware(lot.hard_close_at) < _aware(lot.end_at):
        lot.hard_close_at = lot.end_at
    if body.minutesRemaining * 60 <= lot.soft_window_s and lot.state == "OPEN":
        lot.state = "CLOSING"
    return {"endAt": _iso(lot.end_at), "state": lot.state}


@router.post("/demo/awards/{award_id}/force-lapse")
def force_lapse(award_id: str, principal: Principal = Depends(require_roles("R-DEMO")), session: Session = Depends(get_db)):
    award = session.get(Award, award_id)
    lapse_award(session, award, "DEMO_FORCE")
    lot = session.get(Lot, award.lot_id)
    return {"awardState": award.state, "lotState": lot.state}


@router.get("/demo/outbox")
def outbox(principal: Principal = Depends(require_roles("R-DEMO", "R-ADM")), session: Session = Depends(get_db)):
    rows = session.query(Notification).filter_by(channel="EMAIL").order_by(Notification.created_at.desc()).limit(30).all()
    return {"items": [{"to": row.recipient_id, "title": row.title_en, "body": row.body_en, "at": _iso(row.created_at)} for row in rows]}
