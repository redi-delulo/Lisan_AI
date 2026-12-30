"""Competitions (math, science, English, coding) run by Lisan on the exam engine.

Learners
- GET  /competitions                       published competitions, with my registration
- GET  /competitions/{id}
- POST /competitions/{id}/register         {show_name}
- POST /competitions/{id}/start            starts (or resumes) my single attempt inside the time window
- GET  /competitions/{id}/results          after staff publish results

Staff (competitions:manage)
- GET/POST /admin/competitions, PATCH /admin/competitions/{id} (drafts only)
- POST /admin/competitions/{id}/publish | cancel | publish-results

Rules: one attempt per person; the paper is only reachable between starts_at and ends_at; correct answers stay
hidden until the competition ends; results are ranked by score, then by time taken; children are never shown by name.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.exams import AttemptView, _questions_of, _student, _view
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.exams.service import expire_if_due
from app.models.base import as_utc, utcnow
from app.models.competition import Competition, CompetitionEntry
from app.models.exams import Assessment, Attempt
from app.models.family import StudentProfile
from app.models.user import Profile
from app.rbac.deps import AuthContext, require_permission
from app.services import audit, family
from app.i18n import tx

router = APIRouter(tags=["competitions"])
Category = Literal["math", "science", "english", "coding", "other"]


# --- Shapes ----------------------------------------------------------------------------------
class CompetitionOut(BaseModel):
    id: str
    title: str
    category: str
    description: str
    rules: str
    grade_min: int
    grade_max: int
    starts_at: datetime
    ends_at: datetime
    phase: str  # upcoming | open | closed | cancelled | draft
    status: str
    questions: int
    max_score: int
    time_limit_minutes: int | None
    entrants: int
    results_published: bool
    registered: bool = False
    show_name: bool = False
    my_attempt_id: str | None = None
    my_attempt_status: str | None = None


class RegisterIn(StrictModel):
    show_name: bool = False


class CompetitionIn(StrictModel):
    title: str = Field(min_length=3, max_length=160)
    category: Category
    description: str = Field(default="", max_length=3000)
    rules: str = Field(default="", max_length=3000)
    grade_min: int = Field(default=1, ge=1, le=12)
    grade_max: int = Field(default=12, ge=1, le=12)
    assessment_id: str
    starts_at: datetime
    ends_at: datetime

    @model_validator(mode="after")
    def _check(self) -> "CompetitionIn":
        if self.grade_min > self.grade_max:
            raise ValueError("grade_min must not be above grade_max")
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
            raise ValueError("start and end times need a time zone")
        if self.ends_at - self.starts_at < timedelta(minutes=10):
            raise ValueError("the competition must be open for at least 10 minutes")
        return self


class ResultRow(BaseModel):
    rank: int
    name: str
    score: int
    max_score: int
    percent: int
    minutes: float
    is_me: bool


class ResultsOut(BaseModel):
    competition: CompetitionOut
    participants: int
    rows: list[ResultRow]
    my_row: ResultRow | None


# --- Helpers ---------------------------------------------------------------------------------
def _phase(c: Competition, now: datetime | None = None) -> str:
    now = now or utcnow()
    if c.status in ("draft", "cancelled"):
        return c.status
    if now < as_utc(c.starts_at):
        return "upcoming"
    return "open" if now <= as_utc(c.ends_at) else "closed"


def _out(db: Session, c: Competition, user_id: str | None = None) -> CompetitionOut:
    a = db.get(Assessment, c.assessment_id)
    aqs = _questions_of(db, a) if a else []
    entrants = db.scalar(select(func.count(CompetitionEntry.id)).where(CompetitionEntry.competition_id == c.id)) or 0
    out = CompetitionOut(
        id=c.id, title=c.title, category=c.category, description=c.description, rules=c.rules, grade_min=c.grade_min, grade_max=c.grade_max,
        starts_at=as_utc(c.starts_at), ends_at=as_utc(c.ends_at), phase=_phase(c), status=c.status, questions=len(aqs),
        max_score=sum(x.points for x in aqs), time_limit_minutes=a.time_limit_minutes if a else None, entrants=entrants,
        results_published=c.results_published_at is not None,
    )
    if user_id:
        e = db.scalar(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.user_id == user_id))
        if e:
            att = db.get(Attempt, e.attempt_id) if e.attempt_id else None
            if att is not None:
                expire_if_due(db, att)
            out.registered, out.show_name = True, e.show_name
            out.my_attempt_id, out.my_attempt_status = (att.id, att.status) if att else (None, None)
    return out


def _visible(db: Session, competition_id: str) -> Competition:
    c = db.get(Competition, competition_id)
    if c is None or c.status == "draft":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Competition not found.")
    return c


def _check_eligible(db: Session, ctx: AuthContext, c: Competition) -> None:
    if family.is_minor(db, ctx.user.id) and family.guardian_status(db, ctx.user.id) != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your parent or guardian needs to approve your account first.")
    grade = db.scalar(select(StudentProfile.grade_level).where(StudentProfile.user_id == ctx.user.id))
    if grade is not None and not (c.grade_min <= grade <= c.grade_max):
        raise HTTPException(status.HTTP_403_FORBIDDEN, tx("This competition is for Grades {low}–{high}.", low=c.grade_min, high=c.grade_max))


# --- Learners --------------------------------------------------------------------------------
@router.get("/competitions", response_model=list[CompetitionOut])
def list_competitions(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> list[CompetitionOut]:
    rows = db.scalars(select(Competition).where(Competition.status.in_(("published", "cancelled"))).order_by(Competition.starts_at.desc())).all()
    out = [_out(db, c, ctx.user.id) for c in rows]
    db.commit()
    order = {"open": 0, "upcoming": 1, "closed": 2, "cancelled": 3}
    return sorted(out, key=lambda o: order.get(o.phase, 9))


@router.get("/competitions/{competition_id}", response_model=CompetitionOut)
def get_competition(competition_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> CompetitionOut:
    out = _out(db, _visible(db, competition_id), ctx.user.id)
    db.commit()
    return out


@router.post("/competitions/{competition_id}/register", response_model=CompetitionOut)
def register(competition_id: str, body: RegisterIn, request: Request, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> CompetitionOut:
    c = _visible(db, competition_id)
    if _phase(c) not in ("upcoming", "open"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Registration is closed for this competition.")
    _check_eligible(db, ctx, c)
    show = body.show_name and not family.is_minor(db, ctx.user.id)  # children are never shown by name
    e = db.scalar(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.user_id == ctx.user.id))
    if e is None:
        db.add(CompetitionEntry(competition_id=c.id, user_id=ctx.user.id, show_name=show))
        audit.record(db, "competition.registered", actor_user_id=ctx.user.id, target_type="competition", target_id=c.id, request=request)
    else:
        e.show_name = show
    db.commit()
    return _out(db, c, ctx.user.id)


@router.post("/competitions/{competition_id}/start", response_model=AttemptView, status_code=status.HTTP_201_CREATED)
def start(competition_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    c = _visible(db, competition_id)
    # Locked: two quick taps (or two devices) must not start two tries.
    e = db.scalar(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.user_id == ctx.user.id).with_for_update())
    if e is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Please register first.")
    if e.attempt_id:
        att = db.get(Attempt, e.attempt_id)
        if att is not None:
            if expire_if_due(db, att):
                db.commit()
                raise HTTPException(status.HTTP_409_CONFLICT, "You have already taken this competition. Each person gets one try.")
            db.commit()
            return _view(db, att)  # resume
    phase = _phase(c)
    if phase != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This competition has not started yet." if phase == "upcoming" else "This competition is closed.")
    _check_eligible(db, ctx, c)
    if not limiter.hit(f"comp:start:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Please wait a little and try again.")
    a = db.get(Assessment, c.assessment_id)
    if a is None or a.status != "published":
        raise HTTPException(status.HTTP_409_CONFLICT, "The competition paper is not ready. Please contact support.")
    aqs = _questions_of(db, a)
    now = utcnow()
    end = as_utc(c.ends_at)
    due = min(now + timedelta(minutes=a.time_limit_minutes), end) if a.time_limit_minutes else end
    att = Attempt(user_id=ctx.user.id, mode="competition", assessment_id=a.id, grade_subject_id=a.grade_subject_id, title=c.title,
                  items=[{"question_id": x.question_id, "points": x.points} for x in aqs], started_at=now,
                  max_score=sum(x.points for x in aqs), due_at=due)
    db.add(att)
    db.flush()
    e.attempt_id = att.id
    db.commit()
    return _view(db, att)


def _display_name(db: Session, user_id: str, show: bool, grade: int | None) -> str:
    if show and not family.is_minor(db, user_id):
        full = (db.scalar(select(Profile.full_name).where(Profile.user_id == user_id)) or "").split()
        if full:
            return f"{full[0]} {full[-1][0]}." if len(full) > 1 else full[0]
    return f"Grade {grade} participant" if grade else "Participant"


def _results(db: Session, c: Competition, me: str | None) -> tuple[int, list[ResultRow], ResultRow | None]:
    entries = db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.attempt_id.is_not(None))).all()
    scored = []
    for e in entries:
        att = db.get(Attempt, e.attempt_id)
        if att is None:
            continue
        expire_if_due(db, att)
        if att.status == "in_progress" or att.score is None:
            continue
        secs = max(0.0, (as_utc(att.submitted_at or att.due_at or att.started_at) - as_utc(att.started_at)).total_seconds())
        grade = db.scalar(select(StudentProfile.grade_level).where(StudentProfile.user_id == e.user_id))
        scored.append((att.score, secs, att.max_score, e, grade))
    scored.sort(key=lambda t: (-t[0], t[1]))
    rows, my_row, prev, rank = [], None, None, 0
    for i, (score, secs, mx, e, grade) in enumerate(scored, start=1):
        key = (score, round(secs))
        if key != prev:
            rank, prev = i, key
        row = ResultRow(rank=rank, name=_display_name(db, e.user_id, e.show_name, grade), score=score, max_score=mx,
                        percent=round(100 * score / mx) if mx else 0, minutes=round(secs / 60, 1), is_me=e.user_id == me)
        rows.append(row)
        if row.is_me:
            my_row = row
    return len(scored), rows, my_row


@router.get("/competitions/{competition_id}/results", response_model=ResultsOut)
def results(competition_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> ResultsOut:
    c = _visible(db, competition_id)
    if c.results_published_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Results are not published yet.")
    n, rows, mine = _results(db, c, ctx.user.id)
    db.commit()
    return ResultsOut(competition=_out(db, c, ctx.user.id), participants=n, rows=rows[:100], my_row=mine)


# --- Staff -----------------------------------------------------------------------------------
_manager = require_permission("competitions:manage")


def _validate_paper(db: Session, body: CompetitionIn) -> None:
    a = db.get(Assessment, body.assessment_id)
    if a is None or a.kind != "competition":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose an exam whose type is “competition”.")
    taken = db.scalar(select(Competition.id).where(Competition.assessment_id == a.id))
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "That exam is already used by another competition. Make a new paper.")


@router.get("/admin/competitions", response_model=list[CompetitionOut])
def admin_list(ctx: AuthContext = Depends(_manager), db: Session = Depends(get_db)) -> list[CompetitionOut]:
    return [_out(db, c) for c in db.scalars(select(Competition).order_by(Competition.created_at.desc()))]


@router.post("/admin/competitions", response_model=CompetitionOut, status_code=status.HTTP_201_CREATED)
def admin_create(body: CompetitionIn, request: Request, ctx: AuthContext = Depends(_manager), db: Session = Depends(get_db)) -> CompetitionOut:
    _validate_paper(db, body)
    c = Competition(**body.model_dump(), created_by=ctx.user.id)
    db.add(c)
    db.flush()
    audit.record(db, "competition.created", actor_user_id=ctx.user.id, target_type="competition", target_id=c.id, request=request)
    db.commit()
    return _out(db, c)


@router.patch("/admin/competitions/{competition_id}", response_model=CompetitionOut)
def admin_update(competition_id: str, body: CompetitionIn, request: Request, ctx: AuthContext = Depends(_manager), db: Session = Depends(get_db)) -> CompetitionOut:
    c = db.get(Competition, competition_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Competition not found.")
    if c.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only drafts can be changed. Cancel it and make a new one if needed.")
    if body.assessment_id != c.assessment_id:
        _validate_paper(db, body)
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    audit.record(db, "competition.updated", actor_user_id=ctx.user.id, target_type="competition", target_id=c.id, request=request)
    db.commit()
    return _out(db, c)


@router.post("/admin/competitions/{competition_id}/{action}", response_model=CompetitionOut)
def admin_action(competition_id: str, action: Literal["publish", "cancel", "publish-results"], request: Request,
                 ctx: AuthContext = Depends(_manager), db: Session = Depends(get_db)) -> CompetitionOut:
    c = db.get(Competition, competition_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Competition not found.")
    now = utcnow()
    if action == "publish":
        a = db.get(Assessment, c.assessment_id)
        if c.status != "draft":
            raise HTTPException(status.HTTP_409_CONFLICT, "Only drafts can be published.")
        if a is None or a.status != "published" or not _questions_of(db, a):
            raise HTTPException(status.HTTP_409_CONFLICT, "Publish the competition paper (with questions) first.")
        if as_utc(c.ends_at) <= now:
            raise HTTPException(status.HTTP_409_CONFLICT, "The end time is already in the past.")
        c.status = "published"
    elif action == "cancel":
        if c.status == "cancelled" or c.results_published_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "This competition cannot be cancelled now.")
        c.status = "cancelled"
    else:
        if c.status != "published" or now <= as_utc(c.ends_at):
            raise HTTPException(status.HTTP_409_CONFLICT, "Results can be published only after the competition has ended.")
        c.results_published_at = now
    audit.record(db, f"competition.{action}", actor_user_id=ctx.user.id, target_type="competition", target_id=c.id, request=request)
    db.commit()
    return _out(db, c)
