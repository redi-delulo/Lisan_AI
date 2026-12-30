"""Class announcements and quiz duels.

Announcements
- POST   /classes/{id}/announcements             teacher: {text} (max 1000 characters, no links/phones/emails)
- GET    /classes/{id}/announcements             teacher, active students, and guardians of a student in the class
- DELETE /classes/{id}/announcements/{ann_id}    teacher
Each new note sends a notice to the class's students, and to the guardians of students under 18.

Quiz duels (only when the teacher turned duels on for the class)
- GET    /classes/{id}/duel-opponents            classmates I can challenge (first names only)
- POST   /duels                                  {class_id, membership_id}: challenge a classmate
- GET    /duels                                  my duels
- POST   /duels/{id}/start                       get the questions (starts my clock; the opponent starting = accepting)
- POST   /duels/{id}/finish                      {answers}: marked on the server
- POST   /duels/{id}/decline                     the opponent says no
Both answer the same 5 checked questions from the class's grade and subject, each in their own time, within 48 hours.
More right answers wins; a tie goes to the faster one. Only first names are shown, and there is no chat.
"""
from __future__ import annotations

import random
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.exams import AnswerIn
from app.api.marketplace import CONTACT
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.exams.service import correct_text, mark, student_view, valid_response
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.classroom import ClassAnnouncement, ClassMember, Classroom, Duel, DuelTurn
from app.models.exams import Question
from app.models.family import ParentChildLink
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import family
from app.services.notices import notify

router = APIRouter(tags=["classes"])

NO_CONTACT = tx("Keep class notes on Lisan: links, phone numbers and email addresses can't be put in them.")
DUEL_SIZE = 5
DUEL_HOURS = 48
DUEL_MAX_SECONDS = 15 * 60


def _first(db: Session, user_id: str | None) -> str:
    u = db.get(User, user_id) if user_id else None
    name = (u.profile.full_name if u and u.profile else "") or ""
    return (name.split() or ["—"])[0]


def _guardians(db: Session, child_id: str) -> list[str]:
    return list(db.scalars(select(ParentChildLink.parent_user_id).where(ParentChildLink.child_user_id == child_id, ParentChildLink.status == "active")))


def _member(db: Session, class_id: str, user_id: str) -> ClassMember | None:
    return db.scalar(select(ClassMember).where(ClassMember.class_id == class_id, ClassMember.student_id == user_id, ClassMember.status == "active"))


# --- Announcements ------------------------------------------------------------------------------
class AnnouncementIn(StrictModel):
    text: str = Field(min_length=1, max_length=1000)


def _ann_out(db: Session, a: ClassAnnouncement) -> dict:
    u = db.get(User, a.author_id) if a.author_id else None
    return {"id": a.id, "text": a.text, "author": (u.profile.full_name if u and u.profile else "") or "—", "created_at": as_utc(a.created_at).isoformat()}


def latest_announcements(db: Session, class_id: str, limit: int = 20) -> list[dict]:
    rows = db.scalars(select(ClassAnnouncement).where(ClassAnnouncement.class_id == class_id).order_by(ClassAnnouncement.created_at.desc()).limit(limit))
    return [_ann_out(db, a) for a in rows]


@router.post("/classes/{class_id}/announcements", status_code=status.HTTP_201_CREATED)
def post_announcement(class_id: str, body: AnnouncementIn, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = db.get(Classroom, class_id)
    if c is None or c.teacher_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    if c.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, "This class is archived. Reopen it first.")
    text = body.text.strip()
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write a short note first.")
    if CONTACT.search(text):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NO_CONTACT)
    if not limiter.hit(f"class-note:{ctx.user.id}", 20, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have posted many notes today. Please try again tomorrow.")
    a = ClassAnnouncement(class_id=c.id, author_id=ctx.user.id, text=text)
    db.add(a)
    db.flush()
    teacher = (ctx.user.profile.full_name if ctx.user.profile else "") or "—"
    for m in db.scalars(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.status == "active")):
        notify(db, db.get(User, m.student_id), "class.announcement", commit=False, email=False, teacher=teacher, class_name=c.name)
        if family.is_minor(db, m.student_id):
            for g in _guardians(db, m.student_id):
                notify(db, db.get(User, g), "class.announcement_child", commit=False, email=False, teacher=teacher, class_name=c.name,
                       name=_first(db, m.student_id))
    db.commit()
    return _ann_out(db, a)


@router.get("/classes/{class_id}/announcements")
def list_announcements(class_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[dict]:
    c = db.get(Classroom, class_id)
    allowed = c is not None and (c.teacher_id == ctx.user.id or _member(db, c.id, ctx.user.id) is not None or any(
        _member(db, c.id, child) for child in db.scalars(select(ParentChildLink.child_user_id).where(
            ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.status == "active"))))
    if not allowed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    return latest_announcements(db, c.id)  # type: ignore[union-attr]


@router.delete("/classes/{class_id}/announcements/{ann_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_announcement(class_id: str, ann_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> Response:
    c = db.get(Classroom, class_id)
    a = db.get(ClassAnnouncement, ann_id)
    if c is None or c.teacher_id != ctx.user.id or a is None or a.class_id != c.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found.")
    db.delete(a)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Quiz duels ---------------------------------------------------------------------------------
def _duel_pool(db: Session, c: Classroom) -> list[Question]:
    if not c.grade_subject_id:
        return []
    return list(db.scalars(select(Question).where(Question.grade_subject_id == c.grade_subject_id, Question.review_status == "approved",
                                                  Question.kind.in_(("single_choice", "true_false")))))


def _duel_class(db: Session, class_id: str, user_id: str) -> Classroom:
    c = db.get(Classroom, class_id)
    if c is None or c.status != "active" or _member(db, c.id, user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    if not c.duels_on:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your teacher has not turned on quiz duels for this class.")
    return c


@router.get("/classes/{class_id}/duel-opponents")
def duel_opponents(class_id: str, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    c = _duel_class(db, class_id, ctx.user.id)
    enough = len(_duel_pool(db, c)) >= DUEL_SIZE
    rows = [{"membership_id": m.id, "name": _first(db, m.student_id)}
            for m in db.scalars(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.status == "active", ClassMember.student_id != ctx.user.id))]
    return {"enough_questions": enough, "opponents": sorted(rows, key=lambda r: r["name"].lower()) if enough else []}


def _expire(db: Session, d: Duel) -> None:
    if d.status == "open" and utcnow() > as_utc(d.expires_at):
        d.status = "expired"


def _turn(db: Session, d: Duel, user_id: str) -> DuelTurn | None:
    return db.scalar(select(DuelTurn).where(DuelTurn.duel_id == d.id, DuelTurn.user_id == user_id))


def _duel_out(db: Session, d: Duel, me: str) -> dict:
    other = d.opponent_id if d.challenger_id == me else d.challenger_id
    mine, theirs = _turn(db, d, me), _turn(db, d, other)
    c = db.get(Classroom, d.class_id)
    out = {"id": d.id, "class_id": d.class_id, "class_name": c.name if c else "", "status": d.status, "i_challenged": d.challenger_id == me,
           "other": _first(db, other), "questions": len(d.question_ids), "expires_at": as_utc(d.expires_at).isoformat(),
           "created_at": as_utc(d.created_at).isoformat(),
           "my_state": "done" if mine and mine.finished_at else ("playing" if mine else "not_started"),
           "other_done": bool(theirs and theirs.finished_at),
           "my_score": mine.score if mine and mine.finished_at else None}
    if d.status in ("done", "expired"):
        out |= {"other_score": theirs.score if theirs and theirs.finished_at else None,
                "my_seconds": mine.seconds if mine and mine.finished_at else None, "other_seconds": theirs.seconds if theirs and theirs.finished_at else None,
                "result": "win" if d.winner_id == me else ("loss" if d.winner_id == other else ("tie" if d.status == "done" else None))}
    return out


class DuelIn(StrictModel):
    class_id: str = Field(min_length=1, max_length=64)
    membership_id: str = Field(min_length=1, max_length=64)


@router.post("/duels", status_code=status.HTTP_201_CREATED)
def challenge(body: DuelIn, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    c = _duel_class(db, body.class_id, ctx.user.id)
    m = db.get(ClassMember, body.membership_id)
    if m is None or m.class_id != c.id or m.status != "active" or m.student_id == ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Classmate not found.")
    pool = _duel_pool(db, c)
    if len(pool) < DUEL_SIZE:
        raise HTTPException(status.HTTP_409_CONFLICT, "There are not enough checked questions for this class's subject yet.")
    pair = or_((Duel.challenger_id == ctx.user.id) & (Duel.opponent_id == m.student_id), (Duel.challenger_id == m.student_id) & (Duel.opponent_id == ctx.user.id))
    for d in db.scalars(select(Duel).where(pair, Duel.status == "open")):
        _expire(db, d)
        if d.status == "open":
            db.commit()
            raise HTTPException(status.HTTP_409_CONFLICT, "You already have an open duel with this classmate.")
    if not limiter.hit(f"duel:{ctx.user.id}", 5, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You can start 5 duels a day. Try again tomorrow.")
    d = Duel(class_id=c.id, challenger_id=ctx.user.id, opponent_id=m.student_id, question_ids=[q.id for q in random.sample(pool, DUEL_SIZE)],
             expires_at=utcnow() + timedelta(hours=DUEL_HOURS))
    db.add(d)
    db.flush()
    notify(db, db.get(User, m.student_id), "duel.invite", commit=False, email=False, name=_first(db, ctx.user.id), class_name=c.name)
    db.commit()
    return _duel_out(db, d, ctx.user.id)


@router.get("/duels")
def my_duels(ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> list[dict]:
    rows = list(db.scalars(select(Duel).where(or_(Duel.challenger_id == ctx.user.id, Duel.opponent_id == ctx.user.id)).order_by(Duel.created_at.desc()).limit(30)))
    for d in rows:
        _expire(db, d)
    db.commit()
    return [_duel_out(db, d, ctx.user.id) for d in rows]


def _own_duel(db: Session, duel_id: str, user_id: str) -> Duel:
    d = db.get(Duel, duel_id)
    if d is None or user_id not in (d.challenger_id, d.opponent_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Duel not found.")
    _expire(db, d)
    return d


@router.post("/duels/{duel_id}/start")
def start_duel(duel_id: str, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    d = _own_duel(db, duel_id, ctx.user.id)
    if d.status != "open":
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This duel is closed.")
    t = _turn(db, d, ctx.user.id)
    if t and t.finished_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already played this duel.")
    if t is None:
        t = DuelTurn(duel_id=d.id, user_id=ctx.user.id, answers=[])
        db.add(t)
    db.commit()
    qs = [db.get(Question, qid) for qid in d.question_ids]
    return {**_duel_out(db, d, ctx.user.id), "started_at": as_utc(t.started_at).isoformat(), "max_seconds": DUEL_MAX_SECONDS,
            "items": [student_view(q) for q in qs if q is not None]}


class DuelAnswer(AnswerIn):
    question_id: str = Field(min_length=1, max_length=64)


class FinishIn(StrictModel):
    answers: list[DuelAnswer] = Field(max_length=DUEL_SIZE)


@router.post("/duels/{duel_id}/finish")
def finish_duel(duel_id: str, body: FinishIn, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    d = _own_duel(db, duel_id, ctx.user.id)
    t = _turn(db, d, ctx.user.id)
    if t is None or t.finished_at or d.status not in ("open",):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This duel is closed." if d.status != "open" else "Start the duel first.")
    given = {a.question_id: a.model_dump(exclude_none=True, exclude={"question_id"}) for a in body.answers}
    marked, score = [], 0
    for qid in d.question_ids:
        q = db.get(Question, qid)
        r = given.get(qid)
        ok = bool(q and r and valid_response(q, r) and mark(q, r))
        score += ok
        marked.append({"question_id": qid, "response": r, "correct": ok})
    now = utcnow()
    t.answers, t.score, t.finished_at = marked, score, now
    t.seconds = min(DUEL_MAX_SECONDS, int((now - as_utc(t.started_at)).total_seconds()))
    other = d.opponent_id if d.challenger_id == ctx.user.id else d.challenger_id
    theirs = _turn(db, d, other)
    if theirs and theirs.finished_at:
        d.status = "done"
        a, b = (t.score, -(t.seconds or 0)), (theirs.score or 0, -(theirs.seconds or 0))
        d.winner_id = ctx.user.id if a > b else (other if b > a else None)
        c = db.get(Classroom, d.class_id)
        for me, them in ((ctx.user.id, other), (other, ctx.user.id)):
            notify(db, db.get(User, me), "duel.result", commit=False, email=False, name=_first(db, them), class_name=c.name if c else "")
    db.commit()
    out = _duel_out(db, d, ctx.user.id)
    if d.status == "done":
        qs = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(d.question_ids)))}
        out["review"] = [{**student_view(qs[i["question_id"]]), "response": i["response"], "is_correct": i["correct"], "correct_answer": correct_text(qs[i["question_id"]])}
                         for i in marked if i["question_id"] in qs]
    return out


@router.get("/duels/{duel_id}")
def get_duel(duel_id: str, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    d = _own_duel(db, duel_id, ctx.user.id)
    db.commit()
    out = _duel_out(db, d, ctx.user.id)
    mine = _turn(db, d, ctx.user.id)
    if d.status == "done" and mine and mine.finished_at:
        qs = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(d.question_ids)))}
        out["review"] = [{**student_view(qs[i["question_id"]]), "response": i["response"], "is_correct": i["correct"], "correct_answer": correct_text(qs[i["question_id"]])}
                         for i in mine.answers if i["question_id"] in qs]
    return out


@router.post("/duels/{duel_id}/decline")
def decline_duel(duel_id: str, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    d = _own_duel(db, duel_id, ctx.user.id)
    if d.opponent_id != ctx.user.id or d.status != "open" or _turn(db, d, ctx.user.id):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This duel can't be declined now.")
    d.status = "declined"
    db.commit()
    return _duel_out(db, d, ctx.user.id)
