"""Teacher classrooms.

Teachers (classes:teach)
- POST   /classes                               create a class (gets a join code)
- GET    /classes/teaching                      my classes
- GET    /classes/{id}                          students, homework and each student's result
- PUT    /classes/memberships/{id}/sharing      {share}: share this week's numbers with the teacher, or stop
                                               (adult students and guardians; a child can only stop)
- GET    /classes/guardian-classes              a guardian's children's classes, with sharing on or off
- GET    /classes/{id}/report                   who needs help and why, homework and this week (app/reports/classroom.py)
- GET    /classes/{id}/report.csv               the same as a spreadsheet file
- PATCH  /classes/{id}                          rename, archive or reopen
- POST   /classes/{id}/new-code                 replace the join code (the old one stops working)
- DELETE /classes/{id}/students/{student_id}    remove a student
- GET    /classes/{id}/homework-options         published quizzes and chapters with practice questions
- POST   /classes/{id}/homework                 set homework; DELETE /classes/{id}/homework/{hw_id}

Students (exams:take)
- POST   /classes/join  {code}                  join; children wait for a guardian
- GET    /classes/me                            my classes with homework and my status
- POST   /classes/{id}/leave

Guardians (family:manage)
- GET    /classes/guardian-requests             children waiting to join a class
- POST   /classes/memberships/{id}/guardian     {decision: allow | decline}

A teacher sees students' names and results on this class's homework; and, when the student (adults) or guardian
(children) agreed on joining, how many days they studied and their practice in this class's subject. Never chats.
"""
from __future__ import annotations

import secrets
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import as_utc, utcnow
from app.models.classroom import ClassMember, Classroom, Homework
from app.models.exams import Assessment, Attempt, Question
from app.models.family import ParentChildLink
from app.models.school import Chapter, Grade, GradeSubject, Subject, Textbook, TextbookVersion
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.school.service import published_chapter
from app.services import family
from app.services.notices import iso, notify
from app.i18n import tx

router = APIRouter(prefix="/classes", tags=["classes"])

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
MAX_CLASSES = 30
MAX_STUDENTS = 200


def _new_code(db: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if not db.scalar(select(Classroom.id).where(Classroom.join_code == code)):
            return code


def _name(db: Session, user_id: str | None) -> str:
    u = db.get(User, user_id) if user_id else None
    return (u.profile.full_name if u and u.profile else "") or "—"


def _gs_label(db: Session, gs_id: str | None) -> dict | None:
    gs = db.get(GradeSubject, gs_id) if gs_id else None
    if gs is None:
        return None
    return {"id": gs.id, "grade": db.get(Grade, gs.grade_id).number, "subject": db.get(Subject, gs.subject_id).name}  # type: ignore[union-attr]


def _own_class(db: Session, ctx: AuthContext, class_id: str) -> Classroom:
    c = db.get(Classroom, class_id)
    # Same answer for "no such class" and "not yours".
    if c is None or c.teacher_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    return c


def _result(db: Session, hw: Homework, student_id: str) -> dict:
    """The student's best submitted try at this homework since it was set."""
    q = select(Attempt).where(Attempt.user_id == student_id, Attempt.status != "in_progress", Attempt.started_at >= hw.created_at)
    q = q.where(Attempt.assessment_id == hw.assessment_id) if hw.kind == "assessment" else q.where(Attempt.chapter_id == hw.chapter_id, Attempt.mode == "chapter_practice")
    tries = list(db.scalars(q))
    if not tries:
        return {"status": "not_started", "best_percent": None, "submitted_at": None, "late": False}
    pct = [round(100 * t.score / t.max_score) for t in tries if t.score is not None and t.max_score]
    first = min(as_utc(t.submitted_at or t.started_at) for t in tries)
    return {"status": "done", "best_percent": max(pct) if pct else None, "submitted_at": first.isoformat(),
            "late": bool(hw.due_at and first > as_utc(hw.due_at)), "tries": len(tries)}


def _hw_out(hw: Homework) -> dict:
    return {"id": hw.id, "title": hw.title, "kind": hw.kind, "assessment_id": hw.assessment_id, "chapter_id": hw.chapter_id,
            "instructions": hw.instructions, "due_at": as_utc(hw.due_at).isoformat() if hw.due_at else None,
            "created_at": as_utc(hw.created_at).isoformat()}


def _homework(db: Session, class_id: str) -> list[Homework]:
    return list(db.scalars(select(Homework).where(Homework.class_id == class_id).order_by(Homework.created_at.desc())))


def _active_members(db: Session, class_id: str) -> list[ClassMember]:
    return list(db.scalars(select(ClassMember).where(ClassMember.class_id == class_id, ClassMember.status == "active")))


# --- Teachers --------------------------------------------------------------------------------
class ClassIn(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    grade_subject_id: str | None = Field(default=None, max_length=64)


def latest_announcements(db: Session, class_id: str, limit: int = 20) -> list[dict]:
    from app.api.class_extras import latest_announcements as _latest
    return _latest(db, class_id, limit)


def _class_card(db: Session, c: Classroom) -> dict:
    members = db.scalars(select(ClassMember.status).where(ClassMember.class_id == c.id)).all()
    return {"id": c.id, "name": c.name, "status": c.status, "join_code": c.join_code, "grade_subject": _gs_label(db, c.grade_subject_id),
            "students": sum(1 for m in members if m == "active"), "waiting": sum(1 for m in members if m == "pending_guardian"),
            "homework": len(_homework(db, c.id)), "created_at": as_utc(c.created_at).isoformat(), "leaderboard_on": c.leaderboard_on,
            "duels_on": c.duels_on}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_class(body: ClassIn, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    if body.grade_subject_id and db.get(GradeSubject, body.grade_subject_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown grade and subject.")
    count = len(db.scalars(select(Classroom.id).where(Classroom.teacher_id == ctx.user.id, Classroom.status == "active")).all())
    if count >= MAX_CLASSES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("You can have up to {n} open classes. Please archive one first.", n=MAX_CLASSES))
    c = Classroom(teacher_id=ctx.user.id, name=body.name.strip(), grade_subject_id=body.grade_subject_id, join_code=_new_code(db))
    db.add(c)
    db.commit()
    return _class_card(db, c)


@router.get("/teaching")
def my_teaching(ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Classroom).where(Classroom.teacher_id == ctx.user.id).order_by(Classroom.status, Classroom.created_at.desc()))
    return [_class_card(db, c) for c in rows]


@router.get("/grade-subjects")
def grade_subjects(ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> list[dict]:
    """Grades and subjects a class can be for."""
    rows = db.execute(select(GradeSubject.id, Grade.number, Subject.name).join(Grade, Grade.id == GradeSubject.grade_id)
                      .join(Subject, Subject.id == GradeSubject.subject_id).order_by(Grade.number, Subject.name))
    return [{"id": i, "grade": n, "subject": sname} for i, n, sname in rows]


@router.get("/me")
def my_classes(ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    out, waiting = [], []
    minor = family.is_minor(db, ctx.user.id)
    for m in db.scalars(select(ClassMember).where(ClassMember.student_id == ctx.user.id, ClassMember.status.in_(("active", "pending_guardian")))):
        c = db.get(Classroom, m.class_id)
        if c is None or c.status != "active":
            continue
        card = {"id": c.id, "name": c.name, "teacher": _name(db, c.teacher_id), "grade_subject": _gs_label(db, c.grade_subject_id)}
        if m.status == "pending_guardian":
            waiting.append(card)
            continue
        card["homework"] = [{**_hw_out(h), **_result(db, h, ctx.user.id)} for h in _homework(db, c.id)]
        # Children can stop sharing themselves; turning it on is their guardian's choice.
        card |= {"membership_id": m.id, "shares_week": m.shares_week, "can_share": not minor, "can_stop": m.shares_week,
                 "leaderboard_on": c.leaderboard_on, "on_board": m.on_board, "can_show_on_board": not minor,
                 "duels_on": c.duels_on, "announcements": latest_announcements(db, c.id, 3)}
        out.append(card)
    return {"classes": out, "waiting_for_guardian": waiting}


@router.get("/guardian-requests")
def guardian_requests(ctx: AuthContext = Depends(require_permission("family:manage")), db: Session = Depends(get_db)) -> list[dict]:
    children = set(db.scalars(select(ParentChildLink.child_user_id).where(ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.status == "active")))
    out: list[dict] = []
    if not children:
        return out
    for m in db.scalars(select(ClassMember).where(ClassMember.status == "pending_guardian", ClassMember.student_id.in_(children))):
        c = db.get(Classroom, m.class_id)
        if c and c.status == "active":
            out.append({"membership_id": m.id, "child": _name(db, m.student_id), "class_name": c.name, "teacher": _name(db, c.teacher_id),
                        "grade_subject": _gs_label(db, c.grade_subject_id), "asked_at": as_utc(m.joined_at).isoformat()})
    return out


@router.get("/guardian-classes")
def guardian_classes(ctx: AuthContext = Depends(require_permission("family:manage")), db: Session = Depends(get_db)) -> list[dict]:
    children = set(db.scalars(select(ParentChildLink.child_user_id).where(ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.status == "active")))
    if not children:
        return []
    out = []
    for m in db.scalars(select(ClassMember).where(ClassMember.status == "active", ClassMember.student_id.in_(children))):
        c = db.get(Classroom, m.class_id)
        if c and c.status == "active":
            out.append({"membership_id": m.id, "child": _name(db, m.student_id), "class_name": c.name, "teacher": _name(db, c.teacher_id),
                        "grade_subject": _gs_label(db, c.grade_subject_id), "shares_week": m.shares_week, "on_board": m.on_board, "board_on": c.leaderboard_on,
                        "class_id": c.id, "announcements": latest_announcements(db, c.id, 3)})
    return sorted(out, key=lambda x: (x["child"], x["class_name"]))


class SharingIn(StrictModel):
    share: bool


@router.put("/memberships/{membership_id}/sharing")
def set_sharing(membership_id: str, body: SharingIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    """Share this week's numbers (days studied, practice in the class's subject) with the teacher, or stop."""
    m = db.scalar(select(ClassMember).where(ClassMember.id == membership_id, ClassMember.status == "active").with_for_update())
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    if m.student_id == ctx.user.id:
        if body.share and family.is_minor(db, ctx.user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Ask your parent or guardian to turn this on.")
    else:
        try:
            family.active_link(db, ctx.user.id, m.student_id)  # a guardian of this student
        except HTTPException:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.") from None
    m.shares_week = body.share
    db.commit()
    return {"shares_week": m.shares_week}


class BoardIn(StrictModel):
    on_board: bool


@router.put("/memberships/{membership_id}/board")
def set_on_board(membership_id: str, body: BoardIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    """Be on the class's weekly board, or not. A child can leave it; putting a child back on is their guardian's choice."""
    m = db.scalar(select(ClassMember).where(ClassMember.id == membership_id, ClassMember.status == "active").with_for_update())
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    if m.student_id == ctx.user.id:
        if body.on_board and family.is_minor(db, ctx.user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Ask your parent or guardian to turn this on.")
    else:
        try:
            family.active_link(db, ctx.user.id, m.student_id)
        except HTTPException:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.") from None
    m.on_board = body.on_board
    db.commit()
    return {"on_board": m.on_board}


@router.get("/{class_id}/board")
def class_board(class_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    """This week's practice board (Monday to Sunday, UTC): first names and points only. Teacher and class members."""
    from app.reports.leaderboard import board

    c = db.get(Classroom, class_id)
    member = c and db.scalar(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.student_id == ctx.user.id,
                                                       ClassMember.status == "active"))
    if c is None or (c.teacher_id != ctx.user.id and member is None):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    if not c.leaderboard_on:
        return {"on": False, "rows": []}
    return {"on": True, **board(db, c, ctx.user.id)}


@router.get("/{class_id}/report")
def class_report_view(class_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    from app.reports.classroom import class_report

    if not limiter.hit(f"class-report:{ctx.user.id}", 120, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    return class_report(db, _own_class(db, ctx, class_id))


@router.get("/{class_id}/report.csv")
def class_report_csv(class_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> Response:
    from app.reports.classroom import class_report, report_csv
    from app.school.uploads import content_disposition

    if not limiter.hit(f"class-report:{ctx.user.id}", 120, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    c = _own_class(db, ctx, class_id)
    body = "\ufeff" + report_csv(class_report(db, c))  # the mark lets spreadsheet programs read Amharic and Arabic names
    return Response(body, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": content_disposition("attachment", f"{c.name} report {utcnow().date().isoformat()}.csv"), "Cache-Control": "no-store"})


@router.get("/{class_id}")
def class_detail(class_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    members = list(db.scalars(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.status.in_(("active", "pending_guardian")))))
    homework = _homework(db, c.id)
    students = []
    for m in sorted(members, key=lambda m: _name(db, m.student_id).lower()):
        row = {"student_id": m.student_id, "name": _name(db, m.student_id), "status": m.status, "joined_at": as_utc(m.joined_at).isoformat()}
        if m.status == "active":
            row["results"] = {h.id: _result(db, h, m.student_id) for h in homework}
        students.append(row)
    return {**_class_card(db, c), "students_list": students, "homework_list": [_hw_out(h) for h in homework]}


class ClassPatch(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    status: Literal["active", "archived"] | None = None
    leaderboard_on: bool | None = None
    duels_on: bool | None = None


@router.patch("/{class_id}")
def update_class(class_id: str, body: ClassPatch, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    if body.name is not None:
        c.name = body.name.strip()
    if body.status is not None:
        c.status = body.status
    if body.leaderboard_on is not None:
        c.leaderboard_on = body.leaderboard_on
    if body.duels_on is not None:
        c.duels_on = body.duels_on
    db.commit()
    return _class_card(db, c)


@router.post("/{class_id}/new-code")
def new_code(class_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    c.join_code = _new_code(db)
    db.commit()
    return _class_card(db, c)


@router.delete("/{class_id}/students/{student_id}")
def remove_student(class_id: str, student_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    m = db.scalar(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.student_id == student_id))
    if m is None or m.status not in ("active", "pending_guardian"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found in this class.")
    m.status = "removed"
    db.commit()
    return _class_card(db, c)


@router.get("/{class_id}/homework-options")
def homework_options(class_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    """What can be set as homework: published quizzes and mock exams, and published chapters that have checked practice questions."""
    c = _own_class(db, ctx, class_id)
    aq = select(Assessment).where(Assessment.status == "published", Assessment.kind != "competition")
    if c.grade_subject_id:
        aq = aq.where(Assessment.grade_subject_id == c.grade_subject_id)
    assessments = [{"id": a.id, "title": a.title, "kind": a.kind, "grade_subject": _gs_label(db, a.grade_subject_id)}
                   for a in db.scalars(aq.order_by(Assessment.published_at.desc()).limit(200))]
    with_questions = set(db.scalars(select(Question.chapter_id).where(Question.review_status == "approved", Question.chapter_id.is_not(None))))
    chapters = []
    cq = (select(Chapter, Textbook).join(TextbookVersion, TextbookVersion.id == Chapter.textbook_version_id)
          .join(Textbook, Textbook.id == TextbookVersion.textbook_id).where(Chapter.id.in_(with_questions)))
    if c.grade_subject_id:
        cq = cq.where(Textbook.grade_subject_id == c.grade_subject_id)
    for ch, tb in db.execute(cq.order_by(Textbook.title, Chapter.number).limit(300)):
        if published_chapter(db, ch.id):
            chapters.append({"id": ch.id, "title": ch.title, "number": ch.number, "textbook": tb.title, "grade_subject": _gs_label(db, tb.grade_subject_id)})
    return {"assessments": assessments, "chapters": chapters}


class HomeworkIn(StrictModel):
    kind: Literal["assessment", "chapter_practice"]
    target_id: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    instructions: str = Field(default="", max_length=2000)
    due_at: datetime | None = None


@router.post("/{class_id}/homework", status_code=status.HTTP_201_CREATED)
def set_homework(class_id: str, body: HomeworkIn, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    if c.status != "active":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This class is archived. Reopen it to set homework.")
    if body.due_at is not None and as_utc(body.due_at) <= utcnow():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The due date must be in the future.")
    if not limiter.hit(f"homework:{ctx.user.id}", 60, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many homework changes. Please try again later.")
    if body.kind == "assessment":
        a = db.get(Assessment, body.target_id)
        if a is None or a.status != "published" or a.kind == "competition":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please choose a published quiz or mock exam.")
        title = a.title
        hw = Homework(class_id=c.id, kind="assessment", assessment_id=a.id, title="")
    else:
        found = published_chapter(db, body.target_id)
        has_q = found and db.scalar(select(Question.id).where(Question.chapter_id == body.target_id, Question.review_status == "approved").limit(1))
        if not has_q:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please choose a chapter that has checked practice questions.")
        title = f"Practice: {found[0].title}"  # type: ignore[index]
        hw = Homework(class_id=c.id, kind="chapter_practice", chapter_id=body.target_id, title="")
    hw.title = ((body.title or "").strip() or title)[:200]
    hw.instructions = body.instructions.strip()
    hw.due_at = as_utc(body.due_at) if body.due_at else None
    hw.created_by = ctx.user.id
    db.add(hw)
    db.flush()
    teacher = _name(db, c.teacher_id)
    for m in _active_members(db, c.id):
        if hw.due_at:
            notify(db, db.get(User, m.student_id), "homework.new", commit=False, email=False, teacher=teacher, title=hw.title,
                   class_name=c.name, when=iso(hw.due_at))
        else:
            notify(db, db.get(User, m.student_id), "homework.new_nodue", commit=False, email=False, teacher=teacher, title=hw.title, class_name=c.name)
    db.commit()
    return _hw_out(hw)


@router.delete("/{class_id}/homework/{homework_id}")
def delete_homework(class_id: str, homework_id: str, ctx: AuthContext = Depends(require_permission("classes:teach")), db: Session = Depends(get_db)) -> dict:
    c = _own_class(db, ctx, class_id)
    hw = db.get(Homework, homework_id)
    if hw is None or hw.class_id != c.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Homework not found.")
    db.delete(hw)
    db.commit()
    return {"deleted": True}


# --- Students ---------------------------------------------------------------------------------
class JoinIn(StrictModel):
    code: str = Field(min_length=4, max_length=12)


@router.post("/join")
def join_class(body: JoinIn, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    # Few tries an hour, so codes cannot be guessed.
    if not limiter.hit(f"class-join:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please check the code with your teacher and try again later.")
    code = body.code.strip().upper().replace(" ", "").replace("-", "")
    c = db.scalar(select(Classroom).where(Classroom.join_code == code, Classroom.status == "active"))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No open class has this code. Please check it with your teacher.")
    if c.teacher_id == ctx.user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This is your own class.")
    m = db.scalar(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.student_id == ctx.user.id))
    if m is not None and m.status == "removed":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your teacher removed you from this class. Please ask your teacher.")
    if m is not None and m.status in ("active", "pending_guardian"):
        return {"status": m.status, "class_name": c.name}
    if len(_active_members(db, c.id)) >= MAX_STUDENTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This class is full.")
    minor = family.is_minor(db, ctx.user.id)
    new_status = "pending_guardian" if minor else "active"
    if m is None:
        m = ClassMember(class_id=c.id, student_id=ctx.user.id, status=new_status)
        db.add(m)
    else:  # left or declined before: ask again
        m.status, m.joined_at, m.decided_by = new_status, utcnow(), None
    # Adults agree by joining (the join form says what the teacher sees); for children, their guardian decides.
    m.shares_week = not minor
    db.flush()
    teacher = _name(db, c.teacher_id)
    if minor:
        guardians = db.scalars(select(ParentChildLink.parent_user_id).where(ParentChildLink.child_user_id == ctx.user.id, ParentChildLink.status == "active")).all()
        if not guardians:
            db.rollback()
            raise HTTPException(status.HTTP_403_FORBIDDEN, "A parent or guardian must be linked to your account before you can join a class.")
        for g in guardians:
            notify(db, db.get(User, g), "class.guardian_approval", commit=False, name=_name(db, ctx.user.id), class_name=c.name, teacher=teacher)
    db.commit()
    return {"status": new_status, "class_name": c.name}


@router.post("/{class_id}/leave")
def leave_class(class_id: str, ctx: AuthContext = Depends(require_permission("exams:take")), db: Session = Depends(get_db)) -> dict:
    m = db.scalar(select(ClassMember).where(ClassMember.class_id == class_id, ClassMember.student_id == ctx.user.id,
                                            ClassMember.status.in_(("active", "pending_guardian"))))
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in this class.")
    m.status = "left"
    db.commit()
    return {"status": "left"}


class GuardianDecisionIn(StrictModel):
    decision: Literal["allow", "decline"]


@router.post("/memberships/{membership_id}/guardian")
def guardian_decision(membership_id: str, body: GuardianDecisionIn, ctx: AuthContext = Depends(require_permission("family:manage")),
                      db: Session = Depends(get_db)) -> dict:
    m = db.get(ClassMember, membership_id)
    if m is None or m.status != "pending_guardian":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found or already decided.")
    try:
        family.active_link(db, ctx.user.id, m.student_id)
    except HTTPException:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found or already decided.") from None
    c = db.get(Classroom, m.class_id)
    m.status = "active" if body.decision == "allow" else "declined"
    m.decided_by = ctx.user.id
    m.shares_week = m.status == "active"  # the allow message says what the teacher sees
    child = db.get(User, m.student_id)
    assert c is not None
    if m.status == "active":
        notify(db, child, "class.joined", commit=False, email=False, class_name=c.name, teacher=_name(db, c.teacher_id))
    else:
        notify(db, child, "class.declined", commit=False, email=False, class_name=c.name)
    db.commit()
    return {"status": m.status}
