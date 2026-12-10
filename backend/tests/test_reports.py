"""Progress reports, weekly parent emails, safety reports (moderation) and the admin overview."""
from __future__ import annotations

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.ai import AIConversation, AIMessage
from app.reports.weekly import run as weekly_run
from app.services.mailer import OUTBOX
from tests.conftest import csrf
from tests.test_exams import published_exam, team
from tests.test_family import child_login, create_child, parent_client
from tests.test_marketplace import book, live_tutor
from tests.test_membership import uid, use_ai
from tests.test_school import grant, user


def take_exam(s, aid, qs, correct=True):
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    s.put(f"/api/v1/exams/attempts/{att['id']}/answers/{qs[0]['id']}", json={"index": 1 if correct else 0}, headers=csrf(s))
    return s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s)).json()


def test_learner_report_counts_real_activity():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    s = user("s@example.com")
    assert s.get("/api/v1/reports/me").json()["days_active"] == 0
    use_ai(uid("s@example.com"), 4)
    res = take_exam(s, aid, qs)  # 2 of 4 points → 50 %
    r = s.get("/api/v1/reports/me?days=7").json()
    assert (r["days_active"], r["ai_messages"], r["exams_finished"], r["exam_average_percent"]) == (1, 4, 1, res["percent"])
    assert len(r["activity"]) == 7 and r["activity"][-1]["ai_messages"] == 4 and r["activity"][-1]["exams"] == 1
    assert r["subjects"] == [{"subject": "Mathematics", "grade": 7, "attempts": 1, "average_percent": 50}]
    assert s.get("/api/v1/reports/me?days=3").status_code == 422
    assert len(s.get("/api/v1/reports/me?days=30").json()["activity"]) == 30


def test_parent_sees_child_report_and_weekly_email():
    mum = parent_client()
    child = create_child(mum)
    use_ai(child["id"], 3)
    r = mum.get(f"/api/v1/family/children/{child['id']}/report").json()
    assert (r["ai_messages"], r["days_active"]) == (3, 1)
    dad = parent_client("dad@example.com")
    assert dad.get(f"/api/v1/family/children/{child['id']}/report").status_code == 404
    OUTBOX.clear()
    with SessionLocal() as db:
        assert weekly_run(db, dry_run=True) == 1 and not OUTBOX
        assert weekly_run(db) == 1
        assert weekly_run(db) == 0  # once per week
    mail = [m for m in OUTBOX if m["subject"] == "Weekly learning report"]
    assert len(mail) == 1 and mail[0]["to"] == "mum@example.com" and "AI tutor messages: 3" in mail[0]["text"]
    # Opting out stops it.
    assert mum.patch("/api/v1/me/profile", json={"weekly_report_email": False}, headers=csrf(mum)).status_code == 200
    assert mum.get("/api/v1/auth/me").json()
    from app.models.audit import AuditLog
    with SessionLocal() as db:
        db.query(AuditLog).filter(AuditLog.action == "report.weekly_sent").delete()
        db.commit()
        assert weekly_run(db) == 0


def test_reports_and_moderation():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    r = s.post("/api/v1/moderation/reports", json={"target_type": "tutor", "target_id": tid, "reason": "contact_outside", "details": "Asked for my phone"}, headers=csrf(s))
    assert r.status_code == 201
    again = s.post("/api/v1/moderation/reports", json={"target_type": "tutor", "target_id": tid, "reason": "spam"}, headers=csrf(s)).json()
    assert again["id"] == r.json()["id"]  # one open report per person and target
    assert s.post("/api/v1/moderation/reports", json={"target_type": "tutor", "target_id": "nope", "reason": "spam"}, headers=csrf(s)).status_code == 404
    # AI answers: only your own conversation's.
    with SessionLocal() as db:
        conv = AIConversation(user_id=uid("student@example.com"), title="t")
        db.add(conv)
        db.flush()
        m = AIMessage(conversation_id=conv.id, role="assistant", content="The capital of Ethiopia is Nairobi.")
        db.add(m)
        db.commit()
        mid = m.id
    eve = user("eve@example.com")
    assert eve.post("/api/v1/moderation/reports", json={"target_type": "ai_message", "target_id": mid, "reason": "wrong_information"}, headers=csrf(eve)).status_code == 404
    assert s.post("/api/v1/moderation/reports", json={"target_type": "ai_message", "target_id": mid, "reason": "wrong_information"}, headers=csrf(s)).status_code == 201
    # A review reported by two people; hiding it resolves both.
    with SessionLocal() as db:
        from app.models.marketplace import Booking, TutorReview
        b = Booking(student_user_id=uid("student@example.com"), tutor_profile_id=tid, start_at=__import__("app.models.base", fromlist=["utcnow"]).utcnow(),
                    end_at=__import__("app.models.base", fromlist=["utcnow"]).utcnow(), duration_minutes=60, subject="Mathematics", status="completed",
                    price_amount=0, currency="ETB")
        db.add(b)
        db.flush()
        rv = TutorReview(booking_id=b.id, tutor_profile_id=tid, student_user_id=b.student_user_id, rating=1, comment="call me on 0911…")
        db.add(rv)
        db.commit()
        rvid = rv.id
    for c in (s, eve):
        c.post("/api/v1/moderation/reports", json={"target_type": "review", "target_id": rvid, "reason": "contact_outside"}, headers=csrf(c))
    assert s.get("/api/v1/admin/moderation/reports").status_code == 403
    queue = admin.get("/api/v1/admin/moderation/reports").json()
    assert len(queue) == 4 and {q["target_type"] for q in queue} == {"tutor", "ai_message", "review"}
    review_report = next(q for q in queue if q["target_type"] == "review")
    assert "call me" in review_report["target_summary"] and review_report["review_hidden"] is False
    out = admin.post(f"/api/v1/admin/moderation/reports/{review_report['id']}/resolve", json={"decision": "resolved", "note": "Hid review", "hide_review": True}, headers=csrf(admin)).json()
    assert out["status"] == "resolved" and out["review_hidden"] is True
    assert len(admin.get("/api/v1/admin/moderation/reports").json()) == 2  # both review reports closed
    assert admin.get(f"/api/v1/tutors/{tid}").json()["reviews"] == 0
    assert admin.post(f"/api/v1/admin/moderation/reports/{review_report['id']}/resolve", json={"decision": "dismissed", "note": "again"}, headers=csrf(admin)).status_code == 409
    tutor_report = next(q for q in queue if q["target_type"] == "tutor")
    assert admin.post(f"/api/v1/admin/moderation/reports/{tutor_report['id']}/resolve", json={"decision": "dismissed", "note": "x", "hide_review": True}, headers=csrf(admin)).status_code == 422
    # Children can report too.
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.post("/api/v1/moderation/reports", json={"target_type": "tutor", "target_id": tid, "reason": "unsafe"}, headers=csrf(kid)).status_code == 201
    assert any(q["reporter_is_minor"] for q in admin.get("/api/v1/admin/moderation/reports").json())


def test_admin_overview():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    use_ai(uid("student@example.com"), 5)
    book(s, tid)
    assert s.get("/api/v1/admin/overview").status_code == 403
    o = admin.get("/api/v1/admin/overview?days=7").json()
    assert o["users_total"] == 3 and o["new_users"] == 3 and len(o["new_users_by_day"]) == 7 and sum(p["value"] for p in o["new_users_by_day"]) == 3
    assert (o["active_learners"], o["ai_messages"], o["tutors_live"], o["bookings_requested"]) == (1, 5, 1, 1)
    assert o["money"] is None  # platform admins without finance access see no money
    grant("admin@example.com", "finance_admin")
    assert admin.get("/api/v1/admin/overview").json()["money"]["received_cents"] == 0
    assert admin.get("/api/v1/admin/overview?days=5").status_code == 422
    _ = select


def test_as_utc_converts_server_time_zone():
    from datetime import datetime, timedelta, timezone
    from app.models.base import as_utc
    ny = timezone(timedelta(hours=-5))
    v = as_utc(datetime(2026, 12, 9, 21, 4, tzinfo=ny))  # = 02:04 UTC on the 10th
    assert v.tzinfo == timezone.utc and v.date().day == 10 and v.hour == 2
