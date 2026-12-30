"""Teacher report for one class: who needs help and why, homework results and this week's practice.

What a teacher sees (and only for students active in their class). The week numbers only for memberships that
agreed to share them (ClassMember.shares_week); older memberships show homework only:
- homework set in this class: done / missing / late and the best score, per student and per homework;
- practice and quizzes in this class's subject (its grade and subject) in the last 7 days;
- how many days in the last 7 the student studied on Lisan (a count only: never what they asked the AI or did
  in other subjects or classes), and the day they last studied.

"Needs help" reasons, so the teacher knows where to start:
- missing: homework whose due time has passed and that was not done;
- low: the student's homework average is under LOW_SCORE percent;
- inactive: no study at all in the last 7 days.

Queries are batched for the whole class (a few queries, whatever the number of students), so a class of 200 is
as quick as a class of 5.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.ai import AIConversation, AIMessage, AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.classroom import ClassMember, Classroom, Homework
from app.models.exams import Attempt
from app.models.user import Profile

LOW_SCORE = 50
WEEK = 7


def _pct(a: Attempt) -> int | None:
    return round(100 * a.score / a.max_score) if a.score is not None and a.max_score else None


def class_report(db: Session, c: Classroom, now: datetime | None = None) -> dict:
    now = now or utcnow()
    since = now - timedelta(days=WEEK)
    members = list(db.scalars(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.status == "active")))
    ids = [m.student_id for m in members]
    sharing = [m.student_id for m in members if m.shares_week]
    homework = list(db.scalars(select(Homework).where(Homework.class_id == c.id).order_by(Homework.created_at)))
    names = {uid: (n or "—") for uid, n in db.execute(select(Profile.user_id, Profile.full_name).where(Profile.user_id.in_(ids)))} if ids else {}

    # --- Homework: every submitted try by these students at these quizzes / chapters, in one query --------------
    tries: dict[tuple[str, str], list[Attempt]] = defaultdict(list)  # (homework id, student id) -> tries
    if ids and homework:
        first_set = min(as_utc(h.created_at) for h in homework)
        quiz_ids = {h.assessment_id for h in homework if h.kind == "assessment" and h.assessment_id}
        chapter_ids = {h.chapter_id for h in homework if h.kind == "chapter_practice" and h.chapter_id}
        cond = []
        if quiz_ids:
            cond.append(Attempt.assessment_id.in_(quiz_ids))
        if chapter_ids:
            cond.append((Attempt.chapter_id.in_(chapter_ids)) & (Attempt.mode == "chapter_practice"))
        if cond:
            rows = db.scalars(select(Attempt).where(Attempt.user_id.in_(ids), Attempt.status != "in_progress", Attempt.started_at >= first_set, or_(*cond)))
            by_target: dict[str, list[Homework]] = defaultdict(list)
            for h in homework:
                by_target[(h.assessment_id if h.kind == "assessment" else h.chapter_id) or ""].append(h)
            for a in rows:
                for h in by_target.get((a.assessment_id if a.mode != "chapter_practice" else a.chapter_id) or "", []):
                    if h.kind == "chapter_practice" and a.mode != "chapter_practice":
                        continue
                    if as_utc(a.started_at) >= as_utc(h.created_at):
                        tries[(h.id, a.user_id)].append(a)

    def result(h: Homework, sid: str) -> dict:
        ts = tries.get((h.id, sid), [])
        if not ts:
            overdue = bool(h.due_at and now > as_utc(h.due_at))
            return {"status": "missing" if overdue else "not_started", "best_percent": None, "late": False}
        pcts = [p for p in (_pct(t) for t in ts) if p is not None]
        first = min(as_utc(t.submitted_at or t.started_at) for t in ts)
        return {"status": "done", "best_percent": max(pcts) if pcts else None, "late": bool(h.due_at and first > as_utc(h.due_at))}

    # --- This week: days studied (any learning activity) and practice in this class's subject -------------------
    days: dict[str, set[date]] = defaultdict(set)
    last_day: dict[str, date] = {}
    subject_week: dict[str, list[int | None]] = defaultdict(list)
    if sharing:
        week = [
            select(AIConversation.user_id, AIMessage.created_at).join(AIMessage, AIMessage.conversation_id == AIConversation.id)
            .where(AIConversation.user_id.in_(sharing), AIMessage.role == "user", AIMessage.created_at >= since),
            select(AIPracticeItem.user_id, AIPracticeItem.created_at).where(AIPracticeItem.user_id.in_(sharing), AIPracticeItem.created_at >= since),
            select(Attempt.user_id, Attempt.submitted_at).where(Attempt.user_id.in_(sharing), Attempt.status != "in_progress", Attempt.submitted_at >= since),
        ]
        for q in week:
            for uid, t in db.execute(q):
                if t is not None:
                    days[uid].add(as_utc(t).date())
        # Last day studied (looking back up to 60 days), one query per kind.
        back = now - timedelta(days=60)
        for model, user_col, time_col, extra in (
            (Attempt, Attempt.user_id, Attempt.submitted_at, Attempt.status != "in_progress"),
            (AIPracticeItem, AIPracticeItem.user_id, AIPracticeItem.created_at, None),
        ):
            q = select(user_col, time_col).where(user_col.in_(sharing), time_col >= back)
            if extra is not None:
                q = q.where(extra)
            for uid, t in db.execute(q):
                if t is not None:
                    d = as_utc(t).date()
                    last_day[uid] = max(last_day.get(uid, d), d)
        for uid, t in db.execute(select(AIConversation.user_id, AIMessage.created_at).join(AIMessage, AIMessage.conversation_id == AIConversation.id)
                                 .where(AIConversation.user_id.in_(sharing), AIMessage.role == "user", AIMessage.created_at >= back)):
            d = as_utc(t).date()
            last_day[uid] = max(last_day.get(uid, d), d)
        if c.grade_subject_id:
            for a in db.scalars(select(Attempt).where(Attempt.user_id.in_(sharing), Attempt.grade_subject_id == c.grade_subject_id,
                                                     Attempt.status != "in_progress", Attempt.submitted_at >= since)):
                subject_week[a.user_id].append(_pct(a))

    students = []
    per_hw: dict[str, list[dict]] = defaultdict(list)
    for sid in ids:
        results = {h.id: result(h, sid) for h in homework}
        for hid, r in results.items():
            per_hw[hid].append(r)
        done = [r for r in results.values() if r["status"] == "done"]
        graded = [r["best_percent"] for r in done if r["best_percent"] is not None]
        avg = round(sum(graded) / len(graded)) if graded else None
        missing = sum(1 for r in results.values() if r["status"] == "missing")
        subj = [p for p in subject_week.get(sid, []) if p is not None]
        reasons = []
        if missing:
            reasons.append("missing")
        if avg is not None and avg < LOW_SCORE:
            reasons.append("low")
        shares = sid in set(sharing)
        if shares and not days.get(sid):
            reasons.append("inactive")
        students.append({
            "student_id": sid, "name": names.get(sid, "—"), "needs_help": reasons,
            "homework_done": len(done), "homework_missing": missing, "homework_late": sum(1 for r in done if r["late"]),
            "homework_average_percent": avg, "results": results,
            "shares_week": shares,
            "days_active_7": len(days.get(sid, ())) if shares else None, "last_active": last_day[sid].isoformat() if sid in last_day else None,
            "subject_practice_7": len(subject_week.get(sid, [])) if shares else None, "subject_average_7": round(sum(subj) / len(subj)) if subj else None,
        })
    students.sort(key=lambda s: (not s["needs_help"], -len(s["needs_help"]), s["name"].lower()))

    hw_out = []
    for h in sorted(homework, key=lambda h: as_utc(h.created_at), reverse=True):
        rs = per_hw.get(h.id, [])
        graded = [r["best_percent"] for r in rs if r["status"] == "done" and r["best_percent"] is not None]
        hw_out.append({"id": h.id, "title": h.title, "due_at": as_utc(h.due_at).isoformat() if h.due_at else None,
                       "done": sum(1 for r in rs if r["status"] == "done"), "missing": sum(1 for r in rs if r["status"] == "missing"),
                       "late": sum(1 for r in rs if r["status"] == "done" and r["late"]),
                       "average_percent": round(sum(graded) / len(graded)) if graded else None})
    all_results = [r for s in students for r in s["results"].values()]
    all_graded = [s["homework_average_percent"] for s in students if s["homework_average_percent"] is not None]
    return {
        "class_id": c.id, "name": c.name, "generated_at": now.isoformat(), "period_days": WEEK, "low_score": LOW_SCORE,
        "summary": {
            "students": len(students), "homework_set": len(homework),
            "completion_percent": round(100 * sum(1 for r in all_results if r["status"] == "done") / len(all_results)) if all_results else None,
            "average_percent": round(sum(all_graded) / len(all_graded)) if all_graded else None,
            "needs_help": sum(1 for s in students if s["needs_help"]),
            "active_this_week": sum(1 for s in students if s["days_active_7"]),
            "sharing_week": sum(1 for s in students if s["shares_week"]),
        },
        "students": students, "homework": hw_out,
    }


def csv_cell(v: object) -> str:
    """One CSV cell. Text starting with = + - @ (or a tab/return) is prefixed with ' so spreadsheets don't run it."""
    s = "" if v is None else str(v)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return '"' + s.replace('"', '""') + '"' if any(ch in s for ch in ',"\n\r') else s


def report_csv(r: dict) -> str:
    head = ["Student", "Needs help", "Homework done", "Homework missing", "Homework late", "Homework average %",
            "Days studied (last 7)", "Last studied", "Practice in this subject (last 7)", "Practice average %"]
    head += [f"HW: {h['title']}" for h in r["homework"]]
    lines = [",".join(csv_cell(x) for x in head)]
    for s in r["students"]:
        row = [s["name"], " ".join(s["needs_help"]), s["homework_done"], s["homework_missing"], s["homework_late"], s["homework_average_percent"],
               s["days_active_7"], s["last_active"], s["subject_practice_7"], s["subject_average_7"]]
        for h in r["homework"]:
            res = s["results"].get(h["id"], {})
            row.append(f"{res.get('best_percent')}%" if res.get("status") == "done" and res.get("best_percent") is not None else res.get("status", ""))
        lines.append(",".join(csv_cell(x) for x in row))
    return "\r\n".join(lines) + "\r\n"
