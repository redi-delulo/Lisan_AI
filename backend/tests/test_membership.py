"""Membership plans: prices, daily AI limits per plan, buying and renewing with Chapa,
parents buying for children, admin price changes."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.db import SessionLocal
from app.membership.service import daily_limit, enforce_plan_quota
from app.models.ai import AIConversation, AIMessage
from app.models.base import as_utc, utcnow
from app.models.membership import Subscription
from app.models.user import User
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_payments import chapa, signed  # noqa: F401  (fixture)
from tests.test_school import user


SEED = {"free": ("Free", 0, 20), "standard": ("Standard", 100, 100), "premium": ("Premium", 200, 300), "platinum": ("Platinum", 3000, 1000)}


@pytest.fixture(autouse=True)
def _reset_plans():
    """Plans are a kept (seeded) table, so undo any test's price changes."""
    from app.models.membership import Plan
    with SessionLocal() as db:
        for p in db.scalars(select(Plan)):
            if p.key in SEED:
                p.name, p.price_birr, p.ai_uses_per_day, p.active, p.period_days = *SEED[p.key], True, 30
        db.commit()
    yield


def uid(email: str) -> str:
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def use_ai(user_id: str, n: int) -> None:
    with SessionLocal() as db:
        conv = AIConversation(user_id=user_id, title="t")
        db.add(conv)
        db.flush()
        for _ in range(n):
            db.add(AIMessage(conversation_id=conv.id, role="user", content="hi"))
        db.commit()


def buy(chapa, payer, plan, for_user_id=None):  # noqa: F811
    r = payer.post("/api/v1/membership/checkout", json={"plan_key": plan, "for_user_id": for_user_id}, headers=csrf(payer))
    assert r.status_code == 201, r.text
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", chapa.inits[-1]["amount"])
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success"})
    assert payer.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200
    return r.json()


def test_plans_and_prices():
    plans = user("s@example.com").get("/api/v1/membership/plans").json()
    assert [(p["key"], p["price_birr"], p["ai_uses_per_day"]) for p in plans] == [
        ("free", 0, 20), ("standard", 100, 100), ("premium", 200, 300), ("platinum", 3000, 1000)]


def test_free_plan_daily_limit():
    s = user("s@example.com")
    me = uid("s@example.com")
    use_ai(me, 19)
    with SessionLocal() as db:
        assert daily_limit(db, me) == (20, "Free")
        enforce_plan_quota(db, me)  # 19 used: still fine
    use_ai(me, 1)
    with SessionLocal() as db, pytest.raises(HTTPException) as e:
        enforce_plan_quota(db, me)
    assert e.value.status_code == 429 and "20 AI messages on the Free plan" in e.value.detail
    status = s.get("/api/v1/membership/me").json()["me"]
    assert (status["plan_key"], status["ai_limit_today"], status["ai_used_today"]) == ("free", 20, 20)


def test_buy_renew_and_change_rules(chapa):  # noqa: F811
    s = user("s@example.com")
    assert s.post("/api/v1/membership/checkout", json={"plan_key": "free"}, headers=csrf(s)).status_code == 404
    pay = buy(chapa, s, "standard")
    sent = chapa.inits[-1]
    assert (sent["amount"], sent["currency"]) == ("100.00", "ETB") and sent["return_url"].endswith(f"/pricing?payment={pay['id']}")
    assert s.get(f"/api/v1/payments/{pay['id']}/status").json()["status"] == "paid"
    me = s.get("/api/v1/membership/me").json()["me"]
    first_end = me["ends_at"]
    assert (me["plan_key"], me["ai_limit_today"]) == ("standard", 100)
    use_ai(uid("s@example.com"), 50)
    with SessionLocal() as db:
        enforce_plan_quota(db, uid("s@example.com"))  # 50 < 100
    # Renewing the same plan adds 30 days after the current end.
    buy(chapa, s, "standard")
    with SessionLocal() as db:
        ends = sorted(as_utc(x.ends_at) for x in db.scalars(select(Subscription).where(Subscription.status == "active")))
        assert ends[1] - ends[0] == timedelta(days=30)
    assert s.get("/api/v1/membership/me").json()["me"]["ends_at"] > first_end
    # Changing plan waits until the current one ends.
    r = s.post("/api/v1/membership/checkout", json={"plan_key": "premium"}, headers=csrf(s))
    assert r.status_code == 409 and "Standard" in r.json()["detail"]
    fin = user("money@example.com", "finance_admin")
    assert fin.get("/api/v1/finance/summary").json()["membership_revenue_cents"] == 20000
    assert fin.get("/api/v1/finance/payments?status=paid").json()[0]["subject"] == "Standard plan"


def test_unpaid_checkout_gives_nothing(chapa):  # noqa: F811
    s = user("s@example.com")
    s.post("/api/v1/membership/checkout", json={"plan_key": "platinum"}, headers=csrf(s))
    assert chapa.inits[-1]["amount"] == "3000.00"
    assert s.get("/api/v1/membership/me").json()["me"]["plan_key"] == "free"


def test_parent_buys_for_child_and_children_cannot_pay(chapa):  # noqa: F811
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    assert kid.post("/api/v1/membership/checkout", json={"plan_key": "standard"}, headers=csrf(kid)).status_code == 403
    dad = parent_client("dad@example.com")
    assert dad.post("/api/v1/membership/checkout", json={"plan_key": "standard", "for_user_id": child["id"]}, headers=csrf(dad)).status_code == 404
    buy(chapa, mum, "premium", child["id"])
    view = mum.get("/api/v1/membership/me").json()
    assert view["me"]["plan_key"] == "free" and view["children"][0]["plan_key"] == "premium"
    assert kid.get("/api/v1/membership/me").json()["me"]["ai_limit_today"] == 300
    assert kid.get("/api/v1/membership/me").json()["can_buy_for_self"] is False


def test_admin_changes_prices_without_touching_paid_plans(chapa):  # noqa: F811
    s = user("s@example.com")
    buy(chapa, s, "standard")
    admin = user("admin@example.com", "platform_admin")
    assert s.put("/api/v1/admin/membership/plans/standard", json={}, headers=csrf(s)).status_code in (403, 422)
    body = {"name": "Standard", "price_birr": 120, "period_days": 30, "ai_uses_per_day": 80, "description": "x", "features": ["a"], "active": True}
    r = admin.put("/api/v1/admin/membership/plans/standard", json=body, headers=csrf(admin))
    assert r.status_code == 200 and r.json()["price_birr"] == 120
    assert admin.put("/api/v1/admin/membership/plans/free", json=body | {"name": "Free"}, headers=csrf(admin)).status_code == 422
    assert [p["price_birr"] for p in s.get("/api/v1/membership/plans").json()][1] == 120
    assert s.get("/api/v1/membership/me").json()["me"]["ai_limit_today"] == 100  # bought at 100/day, keeps it
    _ = (json, utcnow)
