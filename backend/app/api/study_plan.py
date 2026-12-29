"""A student's study plan towards an exam (see app/services/study_plan.py for how tasks are chosen)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.exams import _student
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.models.base import as_utc
from app.models.marketplace import StudyPlan
from app.models.user import Profile
from app.rbac.deps import AuthContext
from app.reports.achievements import _zone
from app.services import audit
from app.services.study_plan import TASK_MINUTES, material, plan_view

router = APIRouter(prefix="/study-plan", tags=["study plan"])

MAX_SUBJECTS = 6


class OptionOut(BaseModel):
    grade_subject_id: str
    grade: int
    subject: str
    chapters: int
    mock_exams: int


class PlanIn(StrictModel):
    exam_name: str = Field(min_length=2, max_length=80)
    exam_date: date
    grade_subject_ids: list[str] = Field(min_length=1, max_length=MAX_SUBJECTS)
    minutes_per_day: int = Field(ge=15, le=180)
    days: str = Field(min_length=1, max_length=7, pattern=r"^[0-6]{1,7}$")
    reminder_hour: int | None = Field(default=None, ge=0, le=23)  # set: turn the daily reminder on at this hour


@router.get("/options", response_model=list[OptionOut])
def options(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> list[OptionOut]:
    out = [OptionOut(grade_subject_id=m.grade_subject_id, grade=m.grade, subject=m.subject, chapters=len(m.chapters), mock_exams=len(m.mocks))
           for m in material(db).values()]
    return sorted(out, key=lambda o: (o.grade, o.subject))


def _view(db: Session, user_id: str, plan: StudyPlan | None) -> dict:
    p = db.scalar(select(Profile).where(Profile.user_id == user_id))
    reminder = {"on": bool(p and p.study_reminder), "hour": p.study_reminder_hour if p else 18}
    if plan is None:
        return {"plan": None, "reminder": reminder}
    mats = material(db, list(plan.grade_subject_ids))
    subjects = [{"grade_subject_id": k, "grade": mats[k].grade, "subject": mats[k].subject} for k in plan.grade_subject_ids if k in mats]
    return {"plan": {"exam_name": plan.exam_name, "exam_date": plan.exam_date.isoformat(), "grade_subject_ids": list(plan.grade_subject_ids),
                     "subjects": subjects, "minutes_per_day": plan.minutes_per_day, "days": plan.days, "tasks_per_day": max(1, plan.minutes_per_day // TASK_MINUTES),
                     "created_at": as_utc(plan.created_at).isoformat()},
            "reminder": reminder, **plan_view(db, user_id, plan, datetime.now(timezone.utc))}


@router.get("")
def my_plan(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    out = _view(db, ctx.user.id, db.scalar(select(StudyPlan).where(StudyPlan.user_id == ctx.user.id)))
    db.commit()
    return out


@router.put("")
def save_plan(body: PlanIn, request: Request, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    today = datetime.now(timezone.utc).astimezone(_zone(db, ctx.user.id)).date()
    if not today < body.exam_date <= today + timedelta(days=400):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose an exam date in the future, within the next year.")
    if body.minutes_per_day % TASK_MINUTES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose the time a day in steps of 15 minutes.")
    ids = list(dict.fromkeys(body.grade_subject_ids))
    if any(i not in material(db) for i in ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose subjects that have practice questions.")
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == ctx.user.id)) or StudyPlan(user_id=ctx.user.id)
    plan.exam_name, plan.exam_date, plan.grade_subject_ids = body.exam_name.strip(), body.exam_date, ids
    plan.minutes_per_day, plan.days = body.minutes_per_day, "".join(sorted(set(body.days)))
    db.add(plan)
    if body.reminder_hour is not None:
        p = db.scalar(select(Profile).where(Profile.user_id == ctx.user.id))
        if p is not None:
            p.study_reminder, p.study_reminder_hour = True, body.reminder_hour
    audit.record(db, "study_plan.saved", actor_user_id=ctx.user.id, target_type="study_plan", target_id=plan.id or "", request=request)
    db.commit()
    return _view(db, ctx.user.id, plan)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def remove_plan(request: Request, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> None:
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == ctx.user.id))
    if plan is not None:
        db.delete(plan)
        audit.record(db, "study_plan.removed", actor_user_id=ctx.user.id, target_type="study_plan", target_id=plan.id, request=request)
        db.commit()


def child_plan(db: Session, child_id: str) -> dict | None:
    """For a parent: the child's plan and this week's numbers (no answers)."""
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == child_id))
    if plan is None:
        return None
    v = plan_view(db, child_id, plan, datetime.now(timezone.utc))
    return {"exam_name": plan.exam_name, "exam_date": plan.exam_date.isoformat(), "days_left": v["days_left"],
            "planned": sum(d["planned"] for d in v["week"]), "done": sum(d["done"] for d in v["week"])}
