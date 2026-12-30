"""Payments: the 25/75 split, Chapa checkout and verification (real adapter, mocked HTTP), webhook
signatures, refunds, tutor earnings and payouts, finance tools, guardians paying for children."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.api.payments import provider_dep
from app.core import config
from app.core.db import SessionLocal
from app.main import app
from app.models.audit import AuditLog
from app.models.base import utcnow
from app.models.marketplace import Booking
from app.models.payments import Payment
from app.payments.providers import ChapaProvider
from app.payments.service import split
from app.services.mailer import OUTBOX
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_marketplace import book, live_tutor
from tests.test_school import user

HOOK = "webhook-secret-for-tests"


class FakeChapa:
    """Pretends to be api.chapa.co. `paid[tx_ref] = (status, amount)` controls what verify answers."""

    def __init__(self) -> None:
        self.inits: list[dict] = []
        self.paid: dict[str, tuple[str, str]] = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer CHASECK_TEST-x"
        if request.url.path.endswith("/transaction/initialize"):
            body = json.loads(request.content)
            self.inits.append(body)
            return httpx.Response(200, json={"message": "Hosted Link", "status": "success", "data": {"checkout_url": f"https://checkout.chapa.co/checkout/payment/{body['tx_ref']}"}})
        ref = request.url.path.rsplit("/", 1)[-1]
        if ref not in self.paid:
            return httpx.Response(404, json={"message": "Payment not paid yet", "status": None, "data": None})
        st, amount = self.paid[ref]
        return httpx.Response(200, json={"message": "Payment details", "status": "success",
                                         "data": {"status": st, "amount": amount, "currency": "ETB", "tx_ref": ref, "reference": "APabc123", "charge": 3.5}})


@pytest.fixture
def chapa():
    fake = FakeChapa()
    prov = ChapaProvider("CHASECK_TEST-x", HOOK, "https://api.chapa.co/v1", client=httpx.Client(transport=httpx.MockTransport(fake.handler)))
    app.dependency_overrides[provider_dep] = lambda: prov
    yield fake
    app.dependency_overrides.pop(provider_dep, None)


def signed(body: dict) -> tuple[bytes, dict]:
    raw = json.dumps(body).encode()
    return raw, {"x-chapa-signature": hmac.new(HOOK.encode(), raw, hashlib.sha256).hexdigest(), "content-type": "application/json"}


def accepted_lesson(student=None, far=False):
    admin, tc, tid = live_tutor()
    s = student or user("student@example.com")
    times = s.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()
    start = times[-1] if far else times[0]
    b = book(s, tid, start).json()
    acc = tc.post(f"/api/v1/bookings/{b['id']}/accept", headers=csrf(tc)).json()
    assert acc["payment_status"] == "awaiting_payment"
    return admin, tc, s, b["id"]


def pay(chapa, payer, booking_id, amount="400.00"):
    r = payer.post(f"/api/v1/payments/bookings/{booking_id}/checkout", headers=csrf(payer))
    assert r.status_code == 201, r.text
    p = r.json()
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", amount)
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success", "amount": amount, "currency": "ETB"})
    assert payer.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200
    return p, ref


def test_split_is_25_75_in_santim():
    assert split(40000) == (10000, 30000)
    assert split(333) == (83, 250)  # 83.25 rounds to 83; the tutor gets the rest
    assert sum(split(12345)) == 12345


def test_payments_off_without_keys():
    app.dependency_overrides[provider_dep] = lambda: None
    try:
        admin, tc, s, bid = accepted_lesson()
        assert s.get("/api/v1/payments/config").json()["enabled"] is False
        r = s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s))
        assert r.status_code == 503 and "not set up" in r.json()["detail"]
    finally:
        app.dependency_overrides.pop(provider_dep, None)


def test_checkout_verify_webhook_and_lesson_unlock(chapa):
    admin, tc, s, bid = accepted_lesson()
    tc.patch(f"/api/v1/bookings/{bid}/meeting", json={"meeting_url": "https://meet.jit.si/lisan-1"}, headers=csrf(tc))
    mine = s.get("/api/v1/bookings").json()[0]
    assert mine["can_pay"] and mine["meeting_url"] is None  # link hidden until paid
    eve = user("eve@example.com")
    assert eve.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(eve)).status_code == 404
    r = s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s))
    p = r.json()
    sent = chapa.inits[-1]
    assert (sent["amount"], sent["currency"], sent["email"]) == ("400.00", "ETB", "student@example.com")
    assert sent["return_url"].endswith(f"/bookings?payment={p['id']}") and sent["callback_url"].endswith("/api/v1/payments/chapa/callback")
    assert p["checkout_url"].startswith("https://checkout.chapa.co/") and p["status"] == "initiated"
    ref = sent["tx_ref"]
    # Not paid yet → stays open.
    assert s.get(f"/api/v1/payments/{p['id']}/status").json()["status"] == "initiated"
    # Forged webhooks are refused.
    raw, headers = signed({"tx_ref": ref, "status": "success"})
    assert s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers | {"x-chapa-signature": "0" * 64}).status_code == 401
    assert s.post("/api/v1/payments/chapa/webhook", content=raw, headers={"content-type": "application/json"}).status_code == 401
    # A correctly signed webhook still can't mark it paid unless Chapa's verify API agrees.
    assert s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200
    assert s.get(f"/api/v1/payments/{p['id']}/status").json()["status"] == "initiated"
    chapa.paid[ref] = ("success", "400.00")
    assert s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200
    assert s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200  # repeat is harmless
    with SessionLocal() as db:
        pay_row = db.scalar(select(Payment).where(Payment.tx_ref == ref))
        assert (pay_row.status, pay_row.platform_fee_cents, pay_row.tutor_amount_cents, pay_row.provider_reference) == ("paid", 10000, 30000, "APabc123")
    mine = s.get("/api/v1/bookings").json()[0]
    assert (mine["payment_status"], mine["can_pay"], mine["meeting_url"]) == ("paid", False, "https://meet.jit.si/lisan-1")
    assert any(m["subject"] == "A lesson was paid" for m in OUTBOX) and any(m["subject"] == "Payment received" for m in OUTBOX)
    assert s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s)).status_code == 409  # already paid


def test_wrong_amount_is_not_accepted_and_callback_uses_verify(chapa):
    admin, tc, s, bid = accepted_lesson()
    p = s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s)).json()
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", "1.00")
    assert s.get(f"/api/v1/payments/chapa/callback?trx_ref={ref}&status=success").status_code == 200
    got = s.get(f"/api/v1/payments/{p['id']}/status").json()
    assert got["status"] == "failed" and "did not match" in got["failure_reason"]
    assert s.get("/api/v1/bookings").json()[0]["payment_status"] == "awaiting_payment"
    # Return page check settles a correct payment.
    p2 = s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s)).json()
    chapa.paid[chapa.inits[-1]["tx_ref"]] = ("success", "400.00")
    assert s.get(f"/api/v1/payments/{p2['id']}/status").json()["status"] == "paid"


def test_refund_rules_and_finance(chapa):
    # Cancelled well ahead → full refund pending, then finance records it.
    admin, tc, s, bid = accepted_lesson(far=True)
    p, _ = pay(chapa, s, bid)
    r = s.post(f"/api/v1/bookings/{bid}/cancel", json={"reason": "Travel"}, headers=csrf(s)).json()
    assert (r["status"], r["payment_status"]) == ("cancelled", "refund_pending")
    fin = user("money@example.com", "finance_admin")
    assert tc.get("/api/v1/finance/summary").status_code == 403
    summary = fin.get("/api/v1/finance/summary").json()
    assert (summary["refunds_waiting"], summary["refunds_pending_cents"]) == (1, 40000)
    assert fin.post(f"/api/v1/finance/payments/{p['id']}/refunded", json={"reference": "RF-1"}, headers=csrf(fin)).json()["status"] == "refunded"
    assert s.get("/api/v1/bookings").json()[0]["payment_status"] == "refunded"
    assert fin.post(f"/api/v1/finance/payments/{p['id']}/refunded", json={"reference": "RF-1"}, headers=csrf(fin)).status_code == 409


def test_late_cancel_keeps_fee_and_tutor_cancel_refunds(chapa):
    admin, tc, s, bid = accepted_lesson()  # the earliest slot: less than 24 h away
    pay(chapa, s, bid)
    r = s.post(f"/api/v1/bookings/{bid}/cancel", json={}, headers=csrf(s)).json()
    assert r["payment_status"] == "not_refunded"
    e = tc.get("/api/v1/payments/earnings").json()
    assert (e["available_cents"], e["pending_cents"]) == (30000, 0)
    # Tutor cancels a paid lesson → full refund.
    s2 = user("second@example.com")
    times = s2.get(f"/api/v1/tutors/{r['tutor_id']}/open-times").json()
    b2 = book(s2, r["tutor_id"], times[3]).json()
    tc.post(f"/api/v1/bookings/{b2['id']}/accept", headers=csrf(tc))
    pay(chapa, s2, b2["id"])
    out = tc.post(f"/api/v1/bookings/{b2['id']}/decline", json={"reason": "I am ill"}, headers=csrf(tc)).json()
    assert out["payment_status"] == "refund_pending" and "refund" in out["status_reason"]


def test_earnings_payouts_and_account_privacy(chapa, monkeypatch):
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    e = tc.get("/api/v1/payments/earnings").json()
    assert (e["pending_cents"], e["available_cents"], e["platform_fee_percent"]) == (30000, 0, 25)
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at, b.end_at = utcnow() - timedelta(hours=2), utcnow() - timedelta(hours=1)
        db.commit()
    tc.post(f"/api/v1/bookings/{bid}/complete", headers=csrf(tc))
    e = tc.get("/api/v1/payments/earnings").json()
    assert (e["pending_cents"], e["available_cents"], e["lines"][0]["platform_fee_cents"]) == (0, 30000, 10000)
    assert tc.post("/api/v1/payments/payouts", json={"amount_cents": 20000}, headers=csrf(tc)).status_code == 409  # no account yet
    account = {"method": "bank", "bank_name": "Commercial Bank of Ethiopia", "account_name": "Selam Ahmed", "account_number": "1000123456789"}
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 0)
    r = tc.put("/api/v1/payments/payout-account", json=account, headers=csrf(tc))
    assert r.status_code == 403 and r.headers.get("x-reauth-required") == "1"
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 10)
    acc = tc.put("/api/v1/payments/payout-account", json=account, headers=csrf(tc)).json()
    assert acc["account_last4"] == "6789" and "account_number" not in acc
    with SessionLocal() as db:
        from app.models.payments import PayoutAccount
        assert "1000123456789" not in db.scalar(select(PayoutAccount.account_number_enc))  # encrypted at rest
    assert tc.post("/api/v1/payments/payouts", json={"amount_cents": 5000}, headers=csrf(tc)).status_code == 422   # below minimum
    assert tc.post("/api/v1/payments/payouts", json={"amount_cents": 40000}, headers=csrf(tc)).status_code == 422  # more than earned
    po = tc.post("/api/v1/payments/payouts", json={"amount_cents": 20000}, headers=csrf(tc)).json()
    assert tc.post("/api/v1/payments/payouts", json={"amount_cents": 10000}, headers=csrf(tc)).status_code == 409   # one at a time
    fin = user("money@example.com", "finance_admin")
    listed = fin.get("/api/v1/finance/payouts?status=requested").json()
    assert listed[0]["account_last4"] == "6789" and "account_number" not in listed[0]
    assert fin.get(f"/api/v1/finance/payouts/{po['id']}/account").json()["account_number"] == "1000123456789"
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "payout.account_revealed")) is not None
    assert fin.post(f"/api/v1/finance/payouts/{po['id']}/paid", json={"reference": "CBE-778"}, headers=csrf(fin)).json()["status"] == "paid"
    e = tc.get("/api/v1/payments/earnings").json()
    assert (e["available_cents"], e["paid_out_cents"], e["requested_cents"]) == (10000, 20000, 0)


def test_guardian_pays_for_child(chapa):
    admin, tc, tid = live_tutor(minors=True)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    b = book(kid, tid).json()
    mum.post(f"/api/v1/family/bookings/{b['id']}/approve", headers=csrf(mum))
    tc.post(f"/api/v1/bookings/{b['id']}/accept", headers=csrf(tc))
    assert kid.get("/api/v1/bookings").json()[0]["can_pay"] is False
    assert kid.post(f"/api/v1/payments/bookings/{b['id']}/checkout", headers=csrf(kid)).status_code == 404
    view = mum.get(f"/api/v1/family/children/{child['id']}/bookings").json()[0]
    assert view["can_pay"] is True
    pay(chapa, mum, b["id"])
    assert chapa.inits[-1]["email"] == "mum@example.com"
    assert kid.get("/api/v1/bookings").json()[0]["payment_status"] == "paid"


def test_unpaid_lesson_expires_and_late_payment_is_refunded(chapa):
    admin, tc, s, bid = accepted_lesson()
    p = s.post(f"/api/v1/payments/bookings/{bid}/checkout", headers=csrf(s)).json()
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at, b.end_at = utcnow() - timedelta(minutes=5), utcnow() + timedelta(minutes=55)
        db.commit()
    got = s.get("/api/v1/bookings").json()[0]
    assert (got["status"], got["status_reason"]) == ("expired", "Not paid before the lesson time.")
    chapa.paid[chapa.inits[-1]["tx_ref"]] = ("success", "400.00")
    assert s.get(f"/api/v1/payments/{p['id']}/status").json()["status"] == "refund_pending"  # money arrived too late → returned
