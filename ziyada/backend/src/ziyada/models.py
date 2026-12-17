"""Tables for the pitch prototype. Money is integer halalas. Bids and ledger rows are append-only."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Distributor(Base):
    __tablename__ = "distributor"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(20))  # OPERATOR | CONSIGNOR
    legal_name_ar: Mapped[str] = mapped_column(Text)
    legal_name_en: Mapped[str] = mapped_column(Text)
    cr_number: Mapped[str] = mapped_column(String(10), unique=True)
    vat_number: Mapped[str] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    branding: Mapped[dict] = mapped_column(JSON, default=dict)


class User(Base):
    __tablename__ = "app_user"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(20))  # STAFF | CONSIGNOR
    distributor_id: Mapped[str | None] = mapped_column(ForeignKey("distributor.id"))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    display_name_ar: Mapped[str] = mapped_column(Text)
    display_name_en: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    totp_secret: Mapped[str] = mapped_column(String(64))
    identity_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    roles: Mapped[list["UserRole"]] = relationship(back_populates="user")


class UserRole(Base):
    __tablename__ = "user_role"
    user_id: Mapped[str] = mapped_column(ForeignKey("app_user.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    user: Mapped[User] = relationship(back_populates="roles")


class Bidder(Base):
    __tablename__ = "bidder"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    type: Mapped[str] = mapped_column(String(20), default="RETAIL")
    mobile: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="REGISTERED")
    full_name_ar: Mapped[str] = mapped_column(Text, default="")
    full_name_en: Mapped[str] = mapped_column(Text, default="")
    identity_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    id_last4: Mapped[str] = mapped_column(String(4), default="")
    dob: Mapped[str] = mapped_column(String(10), default="")
    nationality: Mapped[str] = mapped_column(String(40), default="")
    payment_intent: Mapped[str] = mapped_column(String(20), default="CASH")
    locale: Mapped[str] = mapped_column(String(5), default="ar")
    city: Mapped[str] = mapped_column(String(80), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False)
    bot_strategy: Mapped[str] = mapped_column(String(20), default="")
    bot_lot_id: Mapped[str | None] = mapped_column(String(36))
    bot_ceiling: Mapped[int] = mapped_column(BigInteger, default=0)
    bot_active: Mapped[bool] = mapped_column(Boolean, default=False)
    terms_version: Mapped[str] = mapped_column(String(20), default="")
    privacy_version: Mapped[str] = mapped_column(String(20), default="")
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketing_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    auction_terms_version: Mapped[str] = mapped_column(String(20), default="")
    suspended_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    block_reason: Mapped[str] = mapped_column(String(80), default="")
    underage_reason: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BidderAccount(Base):
    __tablename__ = "bidder_account"
    bidder_id: Mapped[str] = mapped_column(ForeignKey("bidder.id"), primary_key=True)
    security_balance: Mapped[int] = mapped_column(BigInteger, default=0)
    locked: Mapped[int] = mapped_column(BigInteger, default=0)
    exposure: Mapped[int] = mapped_column(BigInteger, default=0)
    limit_halalas: Mapped[int] = mapped_column(BigInteger, default=0)


class Vehicle(Base):
    __tablename__ = "vehicle"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    vin: Mapped[str] = mapped_column(String(17), unique=True)
    distributor_id: Mapped[str] = mapped_column(ForeignKey("distributor.id"))
    lane: Mapped[str] = mapped_column(String(1))
    brand_en: Mapped[str] = mapped_column(Text)
    brand_ar: Mapped[str] = mapped_column(Text)
    model_en: Mapped[str] = mapped_column(Text)
    model_ar: Mapped[str] = mapped_column(Text)
    trim_en: Mapped[str] = mapped_column(Text, default="")
    trim_ar: Mapped[str] = mapped_column(Text, default="")
    body_type: Mapped[str] = mapped_column(String(30))
    model_year: Mapped[int] = mapped_column(Integer)
    colour_ext_en: Mapped[str] = mapped_column(Text, default="")
    colour_ext_ar: Mapped[str] = mapped_column(Text, default="")
    colour_int_en: Mapped[str] = mapped_column(Text, default="")
    colour_int_ar: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[list] = mapped_column(JSON, default=list)
    fuel: Mapped[str] = mapped_column(String(30), default="Petrol")
    transmission: Mapped[str] = mapped_column(String(30), default="Automatic")
    odometer_km: Mapped[int] = mapped_column(Integer, default=12)
    city: Mapped[str] = mapped_column(String(80), default="Riyadh")
    yard: Mapped[str] = mapped_column(String(80), default="Demo Yard")
    stock_in_date: Mapped[str] = mapped_column(String(10))
    list_price: Mapped[int] = mapped_column(BigInteger)
    cost_basis: Mapped[int] = mapped_column(BigInteger, default=0)
    floor_halalas: Mapped[int] = mapped_column(BigInteger, default=0)
    warranty: Mapped[dict] = mapped_column(JSON, default=dict)
    conformity_ref: Mapped[str] = mapped_column(String(40), default="SASO-DEMO")
    customs_ref: Mapped[str] = mapped_column(String(40), default="CUST-DEMO")
    status: Mapped[str] = mapped_column(String(20), default="AVAILABLE")
    eligibility_flags: Mapped[list] = mapped_column(JSON, default=list)
    rollover_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    swatch: Mapped[str] = mapped_column(String(20), default="#0B1F3A")


class Lot(Base):
    __tablename__ = "lot"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicle.id"))
    format: Mapped[str] = mapped_column(String(30), default="TIMED_ASCENDING")
    audience: Mapped[str] = mapped_column(String(20), default="RETAIL")
    state: Mapped[str] = mapped_column(String(30), default="DRAFT")
    minimum_bid: Mapped[int] = mapped_column(BigInteger, default=0)
    reserve_halalas: Mapped[int | None] = mapped_column(BigInteger)
    reserve_commitment: Mapped[str] = mapped_column(String(64), default="")
    reserve_set_by: Mapped[str | None] = mapped_column(String(36))
    price: Mapped[int] = mapped_column(BigInteger, default=0)
    leader_bidder_id: Mapped[str | None] = mapped_column(String(36))
    leader_max: Mapped[int] = mapped_column(BigInteger, default=0)
    leader_commit: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seq: Mapped[int] = mapped_column(Integer, default=0)
    last_hash: Mapped[str] = mapped_column(String(64), default="")
    terms_hash: Mapped[str] = mapped_column(String(64), default="")
    bid_count: Mapped[int] = mapped_column(Integer, default=0)
    unique_bidders: Mapped[int] = mapped_column(Integer, default=0)
    next_handle: Mapped[int] = mapped_column(Integer, default=1)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scheduled_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hard_close_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extension_count: Mapped[int] = mapped_column(Integer, default=0)
    security_required: Mapped[int] = mapped_column(BigInteger, default=500_000)
    deposit_amount: Mapped[int] = mapped_column(BigInteger, default=0)
    deposit_window_h: Mapped[int] = mapped_column(Integer, default=48)
    cascade_window_h: Mapped[int] = mapped_column(Integer, default=24)
    cascade_depth: Mapped[int] = mapped_column(Integer, default=3)
    soft_window_s: Mapped[int] = mapped_column(Integer, default=120)
    extension_s: Mapped[int] = mapped_column(Integer, default=120)
    max_extension_s: Mapped[int] = mapped_column(Integer, default=1800)
    owner_user_id: Mapped[str | None] = mapped_column(String(36))
    close_outcome: Mapped[str] = mapped_column(String(40), default="")
    cancel_reason: Mapped[str] = mapped_column(String(40), default="")
    unsold_reason: Mapped[str] = mapped_column(String(40), default="")
    relist_of_lot_id: Mapped[str | None] = mapped_column(String(36))
    terms_frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LotHandle(Base):
    __tablename__ = "lot_handle"
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), primary_key=True)
    bidder_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    handle: Mapped[int] = mapped_column(Integer)


class Bid(Base):
    __tablename__ = "bid"
    __table_args__ = (UniqueConstraint("lot_id", "seq"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    handle: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(20))
    commit_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    server_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    request_id: Mapped[str] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(20), default="WEB")
    payment_intent: Mapped[str] = mapped_column(String(20), default="CASH")
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class ProxyMax(Base):
    __tablename__ = "proxy_max"
    __table_args__ = (UniqueConstraint("lot_id", "bidder_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), index=True)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    max_halalas: Mapped[int] = mapped_column(BigInteger)
    commit_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")


class Watch(Base):
    __tablename__ = "watch"
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), primary_key=True)
    bidder_id: Mapped[str] = mapped_column(String(36), primary_key=True)


class LotTermsAcceptance(Base):
    __tablename__ = "lot_terms_acceptance"
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), primary_key=True)
    bidder_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version: Mapped[str] = mapped_column(String(20))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Award(Base):
    __tablename__ = "award"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), index=True)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    price: Mapped[int] = mapped_column(BigInteger)
    deposit_amount: Mapped[int] = mapped_column(BigInteger)
    security_applied: Mapped[int] = mapped_column(BigInteger, default=0)
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    original_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(40), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AwardLadder(Base):
    __tablename__ = "award_ladder"
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), primary_key=True)
    rank: Mapped[int] = mapped_column(Integer, primary_key=True)
    bidder_id: Mapped[str] = mapped_column(String(36))
    handle: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(BigInteger)
    commit_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Order(Base):
    __tablename__ = "sales_order"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    award_id: Mapped[str] = mapped_column(ForeignKey("award.id"), unique=True)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"))
    bidder_id: Mapped[str] = mapped_column(String(36))
    selling_entity_id: Mapped[str] = mapped_column(String(36))
    lane: Mapped[str] = mapped_column(String(1))
    price_snapshot: Mapped[dict] = mapped_column(JSON)
    total_halalas: Mapped[int] = mapped_column(BigInteger)
    deposit_halalas: Mapped[int] = mapped_column(BigInteger)
    balance_halalas: Mapped[int] = mapped_column(BigInteger)
    payment_mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    balance_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OrderGate(Base):
    __tablename__ = "order_gate"
    order_id: Mapped[str] = mapped_column(ForeignKey("sales_order.id"), primary_key=True)
    gate: Mapped[str] = mapped_column(String(20), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    done_by: Mapped[str | None] = mapped_column(String(36))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payment(Base):
    __tablename__ = "payment"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    purpose: Mapped[str] = mapped_column(String(20))
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    award_id: Mapped[str | None] = mapped_column(String(36))
    order_id: Mapped[str | None] = mapped_column(String(36))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20), default="INITIATED")
    gateway_payment_id: Mapped[str] = mapped_column(String(64), unique=True)
    last4: Mapped[str] = mapped_column(String(4), default="")
    brand: Mapped[str] = mapped_column(String(20), default="")
    authorised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Refund(Base):
    __tablename__ = "refund"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    payment_id: Mapped[str | None] = mapped_column(String(36))
    bidder_id: Mapped[str] = mapped_column(String(36))
    amount: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="REQUESTED")
    requested_by: Mapped[str] = mapped_column(String(36), default="")
    approved_by: Mapped[str | None] = mapped_column(String(36))
    executed_by: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LedgerEntry(Base):
    __tablename__ = "ledger_entry"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    posting_id: Mapped[str] = mapped_column(String(36), index=True)
    account_code: Mapped[str] = mapped_column(String(80), index=True)
    direction: Mapped[str] = mapped_column(String(2))
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), default="SAR")
    ref_type: Mapped[str] = mapped_column(String(40))
    ref_id: Mapped[str] = mapped_column(String(36))
    idempotency_ref: Mapped[str] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SecurityLock(Base):
    __tablename__ = "security_lock"
    lot_id: Mapped[str] = mapped_column(ForeignKey("lot.id"), primary_key=True)
    bidder_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    amount: Mapped[int] = mapped_column(BigInteger)


class Notification(Base):
    __tablename__ = "notification"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    recipient_type: Mapped[str] = mapped_column(String(20))
    recipient_id: Mapped[str] = mapped_column(String(36), index=True)
    template_key: Mapped[str] = mapped_column(String(60))
    channel: Mapped[str] = mapped_column(String(20))
    locale: Mapped[str] = mapped_column(String(5), default="ar")
    title_ar: Mapped[str] = mapped_column(Text, default="")
    title_en: Mapped[str] = mapped_column(Text, default="")
    body_ar: Mapped[str] = mapped_column(Text, default="")
    body_en: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="SENT")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Approval(Base):
    __tablename__ = "approval"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    type: Mapped[str] = mapped_column(String(40))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    requested_by: Mapped[str] = mapped_column(String(36))
    approver_role: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    decided_by: Mapped[str | None] = mapped_column(String(36))
    decision_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_event"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor_type: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[str] = mapped_column(String(36))
    role: Mapped[str] = mapped_column(String(20), default="")
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(Text, default="")
    prev_hash: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64), default="")


class Dispute(Base):
    __tablename__ = "dispute"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    opened_by: Mapped[str] = mapped_column(String(36))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    decision: Mapped[str] = mapped_column(Text, default="")
    reviewer_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Strike(Base):
    __tablename__ = "strike"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    award_id: Mapped[str] = mapped_column(String(36))
    reason: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RelatedParty(Base):
    __tablename__ = "related_party"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    identity_hash: Mapped[str] = mapped_column(String(64), unique=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Submission(Base):
    __tablename__ = "consignment_submission"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    distributor_id: Mapped[str] = mapped_column(String(36), index=True)
    vin: Mapped[str] = mapped_column(String(17))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="SUBMITTED")
    rejection_codes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Agreement(Base):
    __tablename__ = "consignment_agreement"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    distributor_id: Mapped[str] = mapped_column(String(36))
    version: Mapped[int] = mapped_column(Integer, default=1)
    commission_bp: Mapped[int] = mapped_column(Integer, default=250)
    floor_note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Settlement(Base):
    __tablename__ = "settlement"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    distributor_id: Mapped[str] = mapped_column(String(36))
    period_from: Mapped[str] = mapped_column(String(10))
    period_to: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    gross: Mapped[int] = mapped_column(BigInteger, default=0)
    commission: Mapped[int] = mapped_column(BigInteger, default=0)
    net_payable: Mapped[int] = mapped_column(BigInteger, default=0)
    created_by: Mapped[str] = mapped_column(String(36), default="")
    approved_by: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SettlementLine(Base):
    __tablename__ = "settlement_line"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    settlement_id: Mapped[str] = mapped_column(ForeignKey("settlement.id"))
    order_id: Mapped[str] = mapped_column(String(36), unique=True)
    hammer: Mapped[int] = mapped_column(BigInteger)
    commission: Mapped[int] = mapped_column(BigInteger)
    net: Mapped[int] = mapped_column(BigInteger)


class Invoice(Base):
    __tablename__ = "invoice"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    order_id: Mapped[str | None] = mapped_column(String(36))
    number: Mapped[str] = mapped_column(String(40), unique=True)
    invoice_type: Mapped[str] = mapped_column(String(20))
    totals: Mapped[dict] = mapped_column(JSON)
    qr_tlv: Mapped[str] = mapped_column(Text, default="")
    pdf_path: Mapped[str] = mapped_column(Text, default="")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Preapproval(Base):
    __tablename__ = "finance_preapproval"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20))
    partner: Mapped[str] = mapped_column(String(40), default="Demo Finance")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OtpChallenge(Base):
    __tablename__ = "otp_challenge"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    mobile: Mapped[str] = mapped_column(String(20), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    terms_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    privacy_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    marketing_consent: Mapped[bool] = mapped_column(Boolean, default=False)


class NafathTxn(Base):
    __tablename__ = "nafath_txn"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    bidder_id: Mapped[str] = mapped_column(String(36), index=True)
    national_id: Mapped[str] = mapped_column(String(10))
    random_number: Mapped[str] = mapped_column(String(2))
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_token"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    family_id: Mapped[str] = mapped_column(String(36), index=True)
    principal_type: Mapped[str] = mapped_column(String(20))
    principal_id: Mapped[str] = mapped_column(String(36))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IdempotencyKey(Base):
    __tablename__ = "idempotency_key"
    __table_args__ = (UniqueConstraint("principal_id", "key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    principal_id: Mapped[str] = mapped_column(String(36))
    key: Mapped[str] = mapped_column(String(80))
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))
    response_status: Mapped[int] = mapped_column(Integer, default=200)
    response_body: Mapped[dict] = mapped_column(JSON, default=dict)


class InboundWebhook(Base):
    __tablename__ = "inbound_webhook"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    provider: Mapped[str] = mapped_column(String(40))
    provider_event_id: Mapped[str] = mapped_column(String(80), unique=True)
    body: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSetting(Base):
    __tablename__ = "app_setting"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clock_factor: Mapped[int] = mapped_column(Integer, default=1)
    demo_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    platform_terms_version: Mapped[str] = mapped_column(String(20), default="v1")
    privacy_version: Mapped[str] = mapped_column(String(20), default="v1")
    auction_terms_version: Mapped[str] = mapped_column(String(20), default="v1")
    nafath_delay_s: Mapped[int] = mapped_column(Integer, default=5)
    templates: Mapped[dict] = mapped_column(JSON, default=dict)
