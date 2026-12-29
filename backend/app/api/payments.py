"""Payments API: lesson checkout (Chapa), provider callbacks, tutor earnings and payouts, finance tools.

Security:
- A payment becomes "paid" only after the provider's verify API confirms the exact amount and currency.
  Webhooks and return links only trigger that check; their contents are never trusted on their own.
- Webhooks must carry a valid HMAC-SHA256 signature.
- Payout account numbers are encrypted at rest; finance staff reveal them one at a time (audit-logged).
"""
from __future__ import annotations

import secrets
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import as_utc, utcnow
from app.models.marketplace import Booking, LessonPackage, TutorProfile
from app.models.membership import Subscription
from app.models.payments import DiscountCode, Payment, Payout, PayoutAccount
from app.models.user import User
from app.payments.providers import Payer, PaymentProvider, PaymentUnavailable, get_payment_provider
from app.payments import discounts
from app.payments.service import apply_verification, earnings, settle, split
from app.rbac.deps import AuthContext, current_auth, require_permission, require_recent_password
from app.services import audit, family
from app.services.notices import iso, notify
from app.services.mfa import decrypt_secret, encrypt_secret
from app.i18n import tx

router = APIRouter(tags=["payments"])

NOT_SET_UP = tx("Online payment is not set up yet. Please try again later.")


def provider_dep() -> PaymentProvider | None:
    return get_payment_provider()


def _require(provider: PaymentProvider | None) -> PaymentProvider:
    if provider is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_SET_UP)
    return provider




def _birr(cents: int) -> str:
    return f"{cents / 100:,.2f} Birr"


# --- Checkout ------------------------------------------------------------------------------------
class CheckoutIn(StrictModel):
    code: str | None = Field(default=None, max_length=24)  # a discount code, if the person has one
    gift_code: str | None = Field(default=None, max_length=24)  # a claimed gift card to pay with (lessons and packages)


def priced(db: Session, user: User, code: str | None, purpose: discounts.Purpose, full_cents: int, tutor_share: bool = True,
           gift_code: str | None = None) -> dict:
    """The Payment amount fields for a checkout, with a discount code taken off, then a gift card used.
    Lisan pays a lesson discount from its share. amount_cents is what is left for Chapa (it can be 0)."""
    from app.payments import gifts

    c, cut = discounts.apply(db, user.id, code, purpose, full_cents)
    paid = full_cents - cut
    tutor_part = split(full_cents)[1] if tutor_share else 0
    card, by_gift = gifts.take(db, user.id, gift_code, paid) if purpose in ("lesson", "package") else (None, 0)
    return {"amount_cents": paid - by_gift, "platform_fee_cents": paid - tutor_part, "tutor_amount_cents": tutor_part,
            "discount_code_id": c.id if c else None, "discount_cents": cut, "gift_card_id": card.id if card else None, "gift_cents": by_gift}


def paid_by_gift(db: Session, p: Payment) -> None:
    """A gift card paid the whole price: no Chapa payment. Confirm the lesson or package now."""
    p.provider, p.status, p.paid_at = "gift", "paid", utcnow()
    if p.purpose == "package":
        pk = db.get(LessonPackage, p.package_id) if p.package_id else None
        if pk is not None:
            pk.status = "active"
    else:
        b = db.get(Booking, p.booking_id) if p.booking_id else None
        if b is not None:
            b.payment_status = "paid"
    _after_paid(db, p)


class PaymentOut(BaseModel):
    id: str
    purpose: str
    booking_id: str | None
    subscription_id: str | None
    status: str
    amount_cents: int
    discount_cents: int = 0
    gift_cents: int = 0
    currency: str
    checkout_url: str | None
    failure_reason: str
    created_at: datetime


def _out(p: Payment) -> PaymentOut:
    return PaymentOut(id=p.id, purpose=p.purpose, booking_id=p.booking_id, subscription_id=p.subscription_id, status=p.status, amount_cents=p.amount_cents, discount_cents=p.discount_cents, gift_cents=p.gift_cents, currency=p.currency,
                      checkout_url=p.checkout_url if p.status == "initiated" else None, failure_reason=p.failure_reason, created_at=as_utc(p.created_at))


def _may_pay(db: Session, user: User, b: Booking) -> bool:
    if family.is_minor(db, b.student_user_id):
        try:
            family.active_link(db, user.id, b.student_user_id)
            return True
        except HTTPException:
            return False
    return b.student_user_id == user.id


@router.get("/payments/config")
def payments_config(provider: PaymentProvider | None = Depends(provider_dep)) -> dict:
    s = get_settings()
    return {"enabled": provider is not None, "provider": provider.name if provider else None, "platform_fee_percent": s.platform_fee_percent,
            "full_refund_hours": s.full_refund_hours, "min_payout_birr": s.min_payout_birr}


@router.post("/payments/bookings/{booking_id}/checkout", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def checkout(booking_id: str, request: Request, body: CheckoutIn | None = Body(default=None), ctx: AuthContext = Depends(current_auth),
             db: Session = Depends(get_db), provider: PaymentProvider | None = Depends(provider_dep)) -> PaymentOut:
    b = db.get(Booking, booking_id)
    if b is None or not _may_pay(db, ctx.user, b):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if b.status != "accepted" or b.payment_status != "awaiting_payment" or as_utc(b.start_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson doesn't need a payment now.")
    if not ctx.user.email:
        raise HTTPException(status.HTTP_409_CONFLICT, "An email address is needed to pay.")
    if not limiter.hit(f"checkout:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many payment attempts. Please wait a little.")
    money = priced(db, ctx.user, body.code if body else None, "lesson", b.price_amount * 100, gift_code=body.gift_code if body else None)
    amount = money["amount_cents"]
    if amount == 0 and money["gift_cents"] > 0:
        p = Payment(booking_id=b.id, payer_user_id=ctx.user.id, provider="gift", tx_ref=f"gift-{secrets.token_hex(12)}", currency=b.currency, **money)
        db.add(p)
        db.flush()
        paid_by_gift(db, p)
        audit.record(db, "payment.paid_by_gift", actor_user_id=ctx.user.id, target_type="payment", target_id=p.id, request=request,
                     details={"gift_cents": p.gift_cents, "booking_id": b.id})
        db.commit()
        return _out(p)
    prov = _require(provider)
    names = (ctx.user.profile.full_name or "Lisan User").split()
    p = Payment(booking_id=b.id, payer_user_id=ctx.user.id, provider=prov.name, tx_ref=f"lisan-{secrets.token_hex(12)}", currency=b.currency, **money)
    db.add(p)
    db.flush()
    s = get_settings()
    try:
        co = prov.initialize(tx_ref=p.tx_ref, amount_cents=amount, currency=b.currency, payer=Payer(ctx.user.email, names[0], " ".join(names[1:])),
                             callback_url=f"{s.api_base_url.rstrip('/')}/api/v1/payments/chapa/callback",
                             return_url=f"{s.web_base_url.rstrip('/')}/bookings?payment={p.id}", title="Lisan Lesson", description=f"{b.subject} lesson")
    except PaymentUnavailable as e:
        p.status, p.failure_reason = "failed", str(e)[:500]
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The payment service is not available right now. Please try again.") from None
    p.checkout_url = co.checkout_url
    audit.record(db, "payment.initiated", actor_user_id=ctx.user.id, target_type="payment", target_id=p.id, request=request,
                 details={"amount_cents": amount, "booking_id": b.id, "discount_cents": p.discount_cents, "gift_cents": p.gift_cents})
    db.commit()
    return _out(p)


def _after_paid(db: Session, p: Payment) -> None:
    if p.purpose == "gift":
        from app.payments.gift_mail import gift_paid

        gift_paid(db, p)
        return
    if p.purpose == "package":
        pk = db.get(LessonPackage, p.package_id) if p.package_id else None
        t = db.get(TutorProfile, pk.tutor_profile_id) if pk else None
        if pk and t:
            tu, st = db.get(User, t.user_id), db.get(User, pk.student_user_id)
            first = ((st.profile.full_name if st and st.profile else "").split() or [""])[0]
            notify(db, tu, "payment.package_sold", commit=False, name=first, n=pk.size, subject=pk.subject)
            notify(db, db.get(User, p.payer_user_id) if p.payer_user_id else None, "payment.package_received", commit=False,
                   amount=_birr(p.amount_cents), n=pk.size, subject=pk.subject, tutor=tu.profile.full_name if tu and tu.profile else "")
        return
    if p.purpose == "membership":
        sub = db.get(Subscription, p.subscription_id) if p.subscription_id else None
        if sub and sub.ends_at:
            notify(db, db.get(User, p.payer_user_id) if p.payer_user_id else None, "payment.membership", commit=False,
                   plan=sub.plan_name, date=f"{as_utc(sub.ends_at):%Y-%m-%d}", amount=_birr(p.amount_cents))
        return
    b = db.get(Booking, p.booking_id) if p.booking_id else None
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    if b and t:
        notify(db, db.get(User, t.user_id), "payment.lesson_paid", commit=False, subject=b.subject, when=iso(b.start_at))
        notify(db, db.get(User, p.payer_user_id) if p.payer_user_id else None, "payment.received", commit=False,
               amount=_birr(p.amount_cents), subject=b.subject, when=iso(b.start_at))


@router.get("/payments/{payment_id}/status", response_model=PaymentOut)
def payment_status(payment_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db),
                   provider: PaymentProvider | None = Depends(provider_dep)) -> PaymentOut:
    """Used after the student returns from the checkout page. Checks with the provider if still open."""
    p = db.get(Payment, payment_id)
    if p is None or p.payer_user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found.")
    if p.status == "initiated" and provider is not None and limiter.hit(f"verify:{p.id}", 30, 600):
        p = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update().execution_options(populate_existing=True))
        assert p is not None
        try:
            if p.status == "initiated" and settle(db, provider, p):
                _after_paid(db, p)
        except PaymentUnavailable:
            pass
        db.commit()
    return _out(p)


def _settle_by_ref(db: Session, provider: PaymentProvider, tx_ref: str) -> None:
    # Locked: the callback, the webhook and the student's page can arrive together; only one may settle the payment.
    p = db.scalar(select(Payment).where(Payment.tx_ref == tx_ref).with_for_update())
    if p is None or p.status != "initiated":
        return
    try:
        if apply_verification(db, p, provider.verify(p.tx_ref)):
            _after_paid(db, p)
    except PaymentUnavailable:
        return
    db.commit()


@router.get("/payments/chapa/callback")
def chapa_callback(trx_ref: str | None = Query(default=None, max_length=64), tx_ref: str | None = Query(default=None, max_length=64),
                   db: Session = Depends(get_db), provider: PaymentProvider | None = Depends(provider_dep)) -> dict:
    """Chapa calls this after a payment. We ignore its status and ask Chapa's verify API instead."""
    ref = trx_ref or tx_ref
    if provider is not None and ref:
        _settle_by_ref(db, provider, ref)
    return {"ok": True}


@router.post("/payments/chapa/webhook")
async def chapa_webhook(request: Request, db: Session = Depends(get_db), provider: PaymentProvider | None = Depends(provider_dep)) -> dict:
    prov = _require(provider)
    raw = await request.body()
    if len(raw) > 64 * 1024 or not prov.valid_webhook(raw, {k.lower(): v for k, v in request.headers.items()}):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature.")
    try:
        event = await request.json()
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid body.") from None
    ref = event.get("tx_ref") or event.get("trx_ref") if isinstance(event, dict) else None
    if isinstance(ref, str) and len(ref) <= 64:
        _settle_by_ref(db, prov, ref)
    return {"ok": True}


# --- Tutor earnings and payouts -------------------------------------------------------------------
def _tutor(db: Session, user_id: str) -> TutorProfile:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user_id))
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You don't have a tutor profile.")
    return t


class PayoutAccountIn(StrictModel):
    method: Literal["bank", "telebirr"]
    bank_name: str = Field(default="", max_length=100)
    account_name: str = Field(min_length=2, max_length=150)
    account_number: str = Field(min_length=6, max_length=34, pattern=r"^[0-9A-Za-z ]+$")


class PayoutAccountOut(BaseModel):
    method: str
    bank_name: str
    account_name: str
    account_last4: str


class PayoutOut(BaseModel):
    id: str
    amount_cents: int
    currency: str
    status: str
    method: str
    bank_name: str
    account_name: str
    account_last4: str
    reference: str | None
    note: str
    created_at: datetime
    processed_at: datetime | None
    tutor_name: str | None = None


class EarningLine(BaseModel):
    booking_id: str
    subject: str
    start_at: datetime
    booking_status: str
    amount_cents: int
    platform_fee_cents: int
    tutor_amount_cents: int


class EarningsOut(BaseModel):
    currency: str
    platform_fee_percent: int
    pending_cents: int
    available_cents: int
    requested_cents: int
    paid_out_cents: int
    min_payout_cents: int
    account: PayoutAccountOut | None
    lines: list[EarningLine]
    payouts: list[PayoutOut]


def _payout_out(db: Session, p: Payout, with_name: bool = False) -> PayoutOut:
    name = None
    if with_name:
        t = db.get(TutorProfile, p.tutor_profile_id)
        u = db.get(User, t.user_id) if t else None
        name = u.profile.full_name if u else None  # type: ignore[union-attr]
    return PayoutOut(id=p.id, amount_cents=p.amount_cents, currency=p.currency, status=p.status, method=p.method, bank_name=p.bank_name,
                     account_name=p.account_name, account_last4=p.account_last4, reference=p.reference, note=p.note, created_at=as_utc(p.created_at),
                     processed_at=as_utc(p.processed_at) if p.processed_at else None, tutor_name=name)


@router.get("/payments/earnings", response_model=EarningsOut)
def my_earnings(ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> EarningsOut:
    t = _tutor(db, ctx.user.id)
    e = earnings(db, t.id)
    acc = db.scalar(select(PayoutAccount).where(PayoutAccount.tutor_profile_id == t.id))
    lines = [EarningLine(booking_id=b.id, subject=b.subject, start_at=as_utc(b.start_at), booking_status=b.status, amount_cents=p.amount_cents,
                         platform_fee_cents=p.platform_fee_cents, tutor_amount_cents=p.tutor_amount_cents)
             for p, b in db.execute(select(Payment, Booking).join(Booking, Booking.id == Payment.booking_id)
                                    .where(Booking.tutor_profile_id == t.id, Payment.status == "paid").order_by(Booking.start_at.desc()).limit(100))]
    from app.payments.service import package_lesson_share

    shares = package_lesson_share(db, t.id)
    for b in db.scalars(select(Booking).where(Booking.id.in_(list(shares))).order_by(Booking.start_at.desc()).limit(100)) if shares else []:
        share = shares[b.id][1]
        fee = share * get_settings().platform_fee_percent // (100 - get_settings().platform_fee_percent)  # shown like other lessons
        lines.append(EarningLine(booking_id=b.id, subject=b.subject, start_at=as_utc(b.start_at), booking_status=b.status, amount_cents=share + fee,
                                 platform_fee_cents=fee, tutor_amount_cents=share))
    lines.sort(key=lambda x: x.start_at, reverse=True)
    payouts = db.scalars(select(Payout).where(Payout.tutor_profile_id == t.id).order_by(Payout.created_at.desc()).limit(50))
    return EarningsOut(currency=t.currency, platform_fee_percent=get_settings().platform_fee_percent, pending_cents=e.pending_cents,
                       available_cents=e.available_cents, requested_cents=e.requested_cents, paid_out_cents=e.paid_out_cents,
                       min_payout_cents=get_settings().min_payout_birr * 100,
                       account=PayoutAccountOut(method=acc.method, bank_name=acc.bank_name, account_name=acc.account_name, account_last4=acc.account_last4) if acc else None,
                       lines=lines, payouts=[_payout_out(db, p) for p in payouts])


def _earning_lines(db: Session, t: TutorProfile) -> list[EarningLine]:
    """Every paid lesson of the tutor (direct payments and package lessons), newest first."""
    from app.payments.service import package_lesson_share

    fee_pct = get_settings().platform_fee_percent
    lines = [EarningLine(booking_id=b.id, subject=b.subject, start_at=as_utc(b.start_at), booking_status=b.status, amount_cents=p.amount_cents,
                         platform_fee_cents=p.platform_fee_cents, tutor_amount_cents=p.tutor_amount_cents)
             for p, b in db.execute(select(Payment, Booking).join(Booking, Booking.id == Payment.booking_id)
                                    .where(Booking.tutor_profile_id == t.id, Payment.status == "paid"))]
    shares = package_lesson_share(db, t.id)
    for b in db.scalars(select(Booking).where(Booking.id.in_(list(shares)))) if shares else []:
        share = shares[b.id][1]
        fee = share * fee_pct // (100 - fee_pct)
        lines.append(EarningLine(booking_id=b.id, subject=b.subject, start_at=as_utc(b.start_at), booking_status=b.status, amount_cents=share + fee,
                                 platform_fee_cents=fee, tutor_amount_cents=share))
    lines.sort(key=lambda x: x.start_at, reverse=True)
    return lines


class MonthOut(BaseModel):
    month: str               # YYYY-MM, in the tutor's time zone
    lessons: int             # lessons taught (and late cancellations) that month
    paid_cents: int          # what students paid for them
    platform_fee_cents: int
    earned_cents: int        # the tutor's share
    upcoming_cents: int      # paid lessons later that month that haven't happened yet
    paid_out_cents: int      # payouts sent that month


class MonthsOut(BaseModel):
    currency: str
    months: list[MonthOut]   # the last 12 months, oldest first (months with nothing are included, as zeros)
    years: list[int]         # years with lessons, for the statement


def _months(db: Session, t: TutorProfile) -> MonthsOut:
    from app.marketplace.service import zone

    tz = zone(t.time_zone)
    now = utcnow().astimezone(tz)
    keys = []
    y, m = now.year, now.month
    for _ in range(12):
        keys.append(f"{y:04d}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    keys.reverse()
    rows = {k: MonthOut(month=k, lessons=0, paid_cents=0, platform_fee_cents=0, earned_cents=0, upcoming_cents=0, paid_out_cents=0) for k in keys}
    years: set[int] = set()
    for line in _earning_lines(db, t):
        local = line.start_at.astimezone(tz)
        years.add(local.year)
        r = rows.get(local.strftime("%Y-%m"))
        if r is None:
            continue
        if line.booking_status in ("completed", "cancelled"):
            r.lessons += 1
            r.paid_cents += line.amount_cents
            r.platform_fee_cents += line.platform_fee_cents
            r.earned_cents += line.tutor_amount_cents
        elif line.booking_status == "accepted":
            r.upcoming_cents += line.tutor_amount_cents
    for p in db.scalars(select(Payout).where(Payout.tutor_profile_id == t.id, Payout.status == "paid")):
        r = rows.get(as_utc(p.processed_at or p.created_at).astimezone(tz).strftime("%Y-%m"))
        if r is not None:
            r.paid_out_cents += p.amount_cents
    return MonthsOut(currency=t.currency, months=list(rows.values()), years=sorted(years, reverse=True))


@router.get("/payments/earnings/months", response_model=MonthsOut)
def my_months(ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> MonthsOut:
    return _months(db, _tutor(db, ctx.user.id))


def _csv_cell(v: object) -> str:
    text = str(v)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):  # never let a spreadsheet run a cell as a formula
        text = "'" + text
    return '"' + text.replace('"', '""') + '"' if any(c in text for c in ',"\n') else text


@router.get("/payments/earnings/statement")
def statement(year: int = Query(ge=2020, le=2100), ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> Response:
    """A CSV statement of one year: each paid lesson that was taught or cancelled late, and each payout sent."""
    from app.marketplace.service import zone

    t = _tutor(db, ctx.user.id)
    tz = zone(t.time_zone)
    rows = [["Date", "Type", "Subject", "Status", "Paid (Birr)", "Lisan fee (Birr)", "Your share (Birr)"]]
    totals = [0, 0, 0]
    money = lambda c: f"{c / 100:.2f}"  # noqa: E731
    for line in reversed(_earning_lines(db, t)):
        local = line.start_at.astimezone(tz)
        if local.year != year or line.booking_status not in ("completed", "cancelled"):
            continue
        rows.append([local.strftime("%Y-%m-%d %H:%M"), "Lesson", line.subject, "Taught" if line.booking_status == "completed" else "Cancelled late",
                     money(line.amount_cents), money(line.platform_fee_cents), money(line.tutor_amount_cents)])
        totals = [totals[0] + line.amount_cents, totals[1] + line.platform_fee_cents, totals[2] + line.tutor_amount_cents]
    rows.append(["", "Total", "", "", money(totals[0]), money(totals[1]), money(totals[2])])
    rows.append([])
    rows.append(["Date", "Type", "Reference", "", "", "", "Amount (Birr)"])
    for p in db.scalars(select(Payout).where(Payout.tutor_profile_id == t.id, Payout.status == "paid").order_by(Payout.processed_at)):
        local = as_utc(p.processed_at or p.created_at).astimezone(tz)
        if local.year == year:
            rows.append([local.strftime("%Y-%m-%d"), "Payout", p.reference or "", "", "", "", money(p.amount_cents)])
    body = "\ufeff" + "\r\n".join(",".join(_csv_cell(c) for c in r) for r in rows) + "\r\n"
    return Response(content=body.encode("utf-8"), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="lisan-earnings-{year}.csv"', "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.put("/payments/payout-account", response_model=PayoutAccountOut)
def set_payout_account(body: PayoutAccountIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                       _recent: AuthContext = Depends(require_recent_password), db: Session = Depends(get_db)) -> PayoutAccountOut:
    t = _tutor(db, ctx.user.id)
    number = body.account_number.replace(" ", "")
    if body.method == "bank" and not body.bank_name.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Enter the bank name.")
    acc = db.scalar(select(PayoutAccount).where(PayoutAccount.tutor_profile_id == t.id)) or PayoutAccount(tutor_profile_id=t.id)
    acc.method, acc.bank_name, acc.account_name = body.method, body.bank_name.strip(), body.account_name.strip()
    acc.account_number_enc, acc.account_last4 = encrypt_secret(number), number[-4:]
    db.add(acc)
    audit.record(db, "payout.account_changed", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    notify(db, ctx.user, "payout.account_changed", method=acc.method, last4=acc.account_last4)
    return PayoutAccountOut(method=acc.method, bank_name=acc.bank_name, account_name=acc.account_name, account_last4=acc.account_last4)


class PayoutIn(StrictModel):
    amount_cents: int = Field(gt=0)


@router.post("/payments/payouts", response_model=PayoutOut, status_code=status.HTTP_201_CREATED)
def request_payout(body: PayoutIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> PayoutOut:
    t = _tutor(db, ctx.user.id)
    # Locked: two requests at the same moment must not both pass the balance check.
    db.execute(select(TutorProfile.id).where(TutorProfile.id == t.id).with_for_update())
    if t.status != "approved":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your tutor profile is not active. Please contact support.")
    acc = db.scalar(select(PayoutAccount).where(PayoutAccount.tutor_profile_id == t.id))
    if acc is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Add your payout account first.")
    if db.scalar(select(Payout.id).where(Payout.tutor_profile_id == t.id, Payout.status == "requested").limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a payout request waiting.")
    e = earnings(db, t.id)
    min_c = get_settings().min_payout_birr * 100
    if body.amount_cents < min_c:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("The smallest payout is {amount} Birr.", amount=f"{min_c / 100:,.2f}"))
    if body.amount_cents > e.available_cents:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("You can request up to {amount} Birr.", amount=f"{e.available_cents / 100:,.2f}"))
    p = Payout(tutor_profile_id=t.id, amount_cents=body.amount_cents, currency=t.currency, method=acc.method, bank_name=acc.bank_name,
               account_name=acc.account_name, account_last4=acc.account_last4, account_number_enc=acc.account_number_enc)
    db.add(p)
    db.flush()
    audit.record(db, "payout.requested", actor_user_id=ctx.user.id, target_type="payout", target_id=p.id, request=request, details={"amount_cents": p.amount_cents})
    db.commit()
    return _payout_out(db, p)


# --- Finance ------------------------------------------------------------------------------------------
class FinancePaymentOut(PaymentOut):
    payer_name: str
    tutor_name: str
    subject: str
    lesson_at: datetime
    platform_fee_cents: int
    tutor_amount_cents: int
    provider_reference: str | None
    refund_reason: str
    refund_reference: str | None
    paid_at: datetime | None
    refund_cents: int | None = None   # part refund (unused package lessons); None = the whole amount
    discount_code: str | None = None  # a discount code used; discount_cents (in PaymentOut) is what it took off
    disputed: bool = False            # a tutor disputes this missed lesson: decide the dispute before refunding


def _fin_payment(db: Session, p: Payment) -> FinancePaymentOut:
    b = db.get(Booking, p.booking_id) if p.booking_id else None
    pk = db.get(LessonPackage, p.package_id) if p.package_id else None
    t = db.get(TutorProfile, b.tutor_profile_id if b else pk.tutor_profile_id) if (b or pk) else None
    tu = db.get(User, t.user_id) if t else None
    pu = db.get(User, p.payer_user_id) if p.payer_user_id else None
    sub = db.get(Subscription, p.subscription_id) if p.subscription_id else None
    return FinancePaymentOut(**_out(p).model_dump(), payer_name=pu.profile.full_name if pu else "", tutor_name=tu.profile.full_name if tu else ("Lisan membership" if sub else ""),  # type: ignore[union-attr]
                             subject=b.subject if b else (f"{pk.size} × {pk.subject} (package)" if pk else f"{sub.plan_name} plan" if sub else ""),
                             lesson_at=as_utc(b.start_at) if b else as_utc(p.created_at), platform_fee_cents=p.platform_fee_cents,
                             tutor_amount_cents=p.tutor_amount_cents, provider_reference=p.provider_reference, refund_reason=p.refund_reason,
                             refund_reference=p.refund_reference, paid_at=as_utc(p.paid_at) if p.paid_at else None, refund_cents=p.refund_cents,
                             discount_code=dc.code if (dc := db.get(DiscountCode, p.discount_code_id) if p.discount_code_id else None) else None,
                             disputed=bool(p.booking_id and _disputed(db, p.booking_id)))


def _disputed(db: Session, booking_id: str) -> bool:
    from app.api.disputes import open_dispute

    return open_dispute(db, booking_id) is not None


@router.get("/finance/summary")
def finance_summary(ctx: AuthContext = Depends(require_permission("finance:read")), db: Session = Depends(get_db)) -> dict:
    def total(col, *where) -> int:  # noqa: ANN001
        return int(db.scalar(select(func.coalesce(func.sum(col), 0)).where(*where)) or 0)
    received = ("paid", "refund_pending", "refunded")
    return {
        "currency": "ETB",
        "gross_received_cents": total(Payment.amount_cents, Payment.status.in_(received)),
        "platform_fees_cents": total(Payment.platform_fee_cents, Payment.status == "paid"),
        "tutor_share_cents": total(Payment.tutor_amount_cents, Payment.status == "paid"),
        "refunds_pending_cents": total(func.coalesce(Payment.refund_cents, Payment.amount_cents), Payment.status == "refund_pending"),
        "refunded_cents": total(func.coalesce(Payment.refund_cents, Payment.amount_cents), Payment.status == "refunded"),
        "payouts_requested_cents": total(Payout.amount_cents, Payout.status == "requested"),
        "payouts_paid_cents": total(Payout.amount_cents, Payout.status == "paid"),
        "membership_revenue_cents": total(Payment.amount_cents, Payment.status == "paid", Payment.purpose == "membership"),
        "discounts_given_cents": total(Payment.discount_cents, Payment.status.in_(received)),
        "refunds_waiting": int(db.scalar(select(func.count(Payment.id)).where(Payment.status == "refund_pending")) or 0),
        "payouts_waiting": int(db.scalar(select(func.count(Payout.id)).where(Payout.status == "requested")) or 0),
    }


@router.get("/finance/payments", response_model=list[FinancePaymentOut])
def finance_payments(status_: str | None = Query(default=None, alias="status", pattern="^(initiated|paid|failed|refund_pending|refunded)$"),
                     ctx: AuthContext = Depends(require_permission("finance:read")), db: Session = Depends(get_db)) -> list[FinancePaymentOut]:
    stmt = select(Payment).order_by(Payment.created_at.desc()).limit(200)
    if status_:
        stmt = stmt.where(Payment.status == status_)
    return [_fin_payment(db, p) for p in db.scalars(stmt)]


class ReferenceIn(StrictModel):
    reference: str = Field(min_length=3, max_length=128)
    note: str = Field(default="", max_length=1000)


@router.post("/finance/payments/{payment_id}/refunded", response_model=FinancePaymentOut)
def mark_refunded(payment_id: str, body: ReferenceIn, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")),
                  db: Session = Depends(get_db)) -> FinancePaymentOut:
    p = db.get(Payment, payment_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found.")
    if p.status != "refund_pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "This payment is not waiting for a refund.")
    from app.api.disputes import open_dispute

    if p.booking_id and open_dispute(db, p.booking_id) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The tutor disputes this missed lesson. Decide the dispute first.")
    p.status, p.refund_reference, p.refunded_at, p.refunded_by = "refunded", body.reference, utcnow(), ctx.user.id
    pk = db.get(LessonPackage, p.package_id) if p.package_id else None
    if pk is not None and pk.status == "refund_pending":
        pk.status = "refunded"
    b = db.get(Booking, p.booking_id) if p.booking_id else None
    if b is not None and b.payment_status == "refund_pending":
        b.payment_status = "refunded"
    audit.record(db, "payment.refunded", actor_user_id=ctx.user.id, target_type="payment", target_id=p.id, request=request,
                 details={"amount_cents": p.refund_cents or p.amount_cents, "reference": body.reference})
    db.commit()
    notify(db, db.get(User, p.payer_user_id) if p.payer_user_id else None, "payment.refund", amount=_birr(p.refund_cents or p.amount_cents), reference=body.reference)
    return _fin_payment(db, p)


@router.get("/finance/payouts", response_model=list[PayoutOut])
def finance_payouts(status_: str | None = Query(default=None, alias="status", pattern="^(requested|paid|rejected)$"),
                    ctx: AuthContext = Depends(require_permission("finance:read")), db: Session = Depends(get_db)) -> list[PayoutOut]:
    stmt = select(Payout).order_by(Payout.created_at.desc()).limit(200)
    if status_:
        stmt = stmt.where(Payout.status == status_)
    return [_payout_out(db, p, with_name=True) for p in db.scalars(stmt)]


@router.get("/finance/payouts/{payout_id}/account")
def reveal_payout_account(payout_id: str, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")), db: Session = Depends(get_db)) -> dict:
    p = db.get(Payout, payout_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payout not found.")
    number = decrypt_secret(p.account_number_enc)
    if number is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The account number can't be read. Ask the tutor to enter it again.")
    audit.record(db, "payout.account_revealed", actor_user_id=ctx.user.id, target_type="payout", target_id=p.id, request=request)
    db.commit()
    return {"method": p.method, "bank_name": p.bank_name, "account_name": p.account_name, "account_number": number}


@router.post("/finance/payouts/{payout_id}/paid", response_model=PayoutOut)
def mark_payout_paid(payout_id: str, body: ReferenceIn, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")),
                     db: Session = Depends(get_db)) -> PayoutOut:
    p = db.get(Payout, payout_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payout not found.")
    if p.status != "requested":
        raise HTTPException(status.HTTP_409_CONFLICT, "This payout was already handled.")
    t = db.get(TutorProfile, p.tutor_profile_id)
    if t is not None and t.user_id == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must process your own payout.")
    p.status, p.reference, p.note, p.processed_by, p.processed_at = "paid", body.reference, body.note, ctx.user.id, utcnow()
    audit.record(db, "payout.paid", actor_user_id=ctx.user.id, target_type="payout", target_id=p.id, request=request,
                 details={"amount_cents": p.amount_cents, "reference": body.reference})
    db.commit()
    notify(db, db.get(User, t.user_id) if t else None, "payout.sent", amount=_birr(p.amount_cents), method=p.method, last4=p.account_last4, reference=body.reference)
    return _payout_out(db, p, with_name=True)


class RejectIn(StrictModel):
    note: str = Field(min_length=3, max_length=1000)


@router.post("/finance/payouts/{payout_id}/reject", response_model=PayoutOut)
def reject_payout(payout_id: str, body: RejectIn, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")),
                  db: Session = Depends(get_db)) -> PayoutOut:
    p = db.get(Payout, payout_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payout not found.")
    if p.status != "requested":
        raise HTTPException(status.HTTP_409_CONFLICT, "This payout was already handled.")
    p.status, p.note, p.processed_by, p.processed_at = "rejected", body.note, ctx.user.id, utcnow()
    audit.record(db, "payout.rejected", actor_user_id=ctx.user.id, target_type="payout", target_id=p.id, request=request)
    db.commit()
    t = db.get(TutorProfile, p.tutor_profile_id)
    notify(db, db.get(User, t.user_id) if t else None, "payout.rejected", note=body.note, amount=_birr(p.amount_cents))
    return _payout_out(db, p, with_name=True)
