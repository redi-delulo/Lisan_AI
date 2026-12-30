"""Messages with tutors: questions before booking, and between lessons.

Safety rules:
- Adults write for themselves. A parent or guardian can write about a linked child. Children (under 18) can't use messages:
  their parent writes for them.
- Only the student or parent starts a conversation; tutors answer. Tutors can't contact people who didn't write first.
- Links, phone numbers and email addresses can't be sent: lessons, payment and contact stay inside Lisan.
- Either side can block a conversation or report it to our team. Our team reads only reported conversations, and each read
  is in the audit log.
- Only approved tutors can be messaged.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.marketplace import CONTACT, _first_name
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.marketplace import MessageThread, TutorMessage, TutorProfile
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import audit, family
from app.services.notices import notify

router = APIRouter(tags=["messages"])

MAX_LEN = 1000
NO_CONTACT = tx("Keep messages on Lisan: links, phone numbers and email addresses can't be sent.")


class ThreadOut(BaseModel):
    id: str
    role: Literal["user", "tutor"]       # which side the viewer is on
    tutor_id: str
    tutor_name: str
    other_name: str                      # the tutor's full name, or the student's / parent's first name for the tutor
    child_name: str | None               # when a parent writes about a child (first name)
    last_message: str
    last_message_at: datetime
    last_from_me: bool
    unread: int
    blocked: bool
    blocked_by_me: bool
    reported: bool
    can_send: bool


class MessageOut(BaseModel):
    id: str
    mine: bool
    sender: Literal["user", "tutor"]
    body: str
    created_at: datetime


class ThreadDetail(ThreadOut):
    messages: list[MessageOut]


def _side(db: Session, th: MessageThread, user_id: str) -> Literal["user", "tutor"] | None:
    if th.user_id == user_id:
        return "user"
    t = db.get(TutorProfile, th.tutor_profile_id)
    return "tutor" if t is not None and t.user_id == user_id else None


def _unread(db: Session, th: MessageThread, side: str) -> int:
    seen = th.user_read_at if side == "user" else th.tutor_read_at
    cond = [TutorMessage.thread_id == th.id, TutorMessage.sender != side]
    if seen is not None:
        cond.append(TutorMessage.created_at > seen)
    return int(db.scalar(select(func.count(TutorMessage.id)).where(*cond)) or 0)


def _thread_out(db: Session, th: MessageThread, side: Literal["user", "tutor"]) -> ThreadOut:
    t = db.get(TutorProfile, th.tutor_profile_id)
    tu = db.get(User, t.user_id) if t else None
    u = db.get(User, th.user_id)
    child = db.get(User, th.child_user_id) if th.child_user_id else None
    last = db.scalar(select(TutorMessage).where(TutorMessage.thread_id == th.id).order_by(TutorMessage.created_at.desc()).limit(1))
    tutor_name = tu.profile.full_name if tu and tu.profile else ""
    live = t is not None and t.status == "approved"
    return ThreadOut(id=th.id, role=side, tutor_id=th.tutor_profile_id, tutor_name=tutor_name,
                     other_name=tutor_name if side == "user" else (_first_name(u) if u else ""),
                     child_name=_first_name(child) if child else None, last_message=last.body if last else "",
                     last_message_at=as_utc(th.last_message_at), last_from_me=bool(last and last.sender == side), unread=_unread(db, th, side),
                     blocked=th.blocked_by is not None, blocked_by_me=th.blocked_by == side, reported=th.reported_at is not None,
                     can_send=th.blocked_by is None and live)


def _clean(text: str) -> str:
    body = text.strip()
    if not body:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write a message first.")
    if CONTACT.search(body):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NO_CONTACT)
    return body


def _no_children(db: Session, user: User) -> None:
    if family.is_minor(db, user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please ask your parent or guardian to message the tutor for you.")
    if user.email is not None and user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")


def _rate(user_id: str) -> None:
    if not limiter.hit(f"msg:{user_id}", 30, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You are sending messages too fast. Please wait a little.")


def _post(db: Session, th: MessageThread, side: Literal["user", "tutor"], sender: User, body: str) -> None:
    """Save a message. The other side gets one notice when a conversation has new messages, not one per message."""
    other_seen = th.tutor_read_at if side == "user" else th.user_read_at
    had_unread = db.scalar(select(TutorMessage.id).where(TutorMessage.thread_id == th.id, TutorMessage.sender == side,
                                                         *( [TutorMessage.created_at > other_seen] if other_seen else [] )).limit(1)) is not None
    now = utcnow()
    db.add(TutorMessage(thread_id=th.id, sender=side, sender_user_id=sender.id, body=body, created_at=now))
    th.last_message_at = now
    if side == "user":
        th.user_read_at = now
    else:
        th.tutor_read_at = now
    db.commit()
    if not had_unread:
        if side == "user":
            t = db.get(TutorProfile, th.tutor_profile_id)
            notify(db, db.get(User, t.user_id) if t else None, "message.to_tutor", name=_first_name(sender))
        else:
            notify(db, db.get(User, th.user_id), "message.from_tutor", tutor=sender.profile.full_name if sender.profile else "")


# --- Conversations -------------------------------------------------------------------------------
@router.get("/messages", response_model=list[ThreadOut])
def my_threads(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[ThreadOut]:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == ctx.user.id))
    cond = [MessageThread.user_id == ctx.user.id]
    if t is not None:
        cond.append(MessageThread.tutor_profile_id == t.id)
    out = []
    for th in db.scalars(select(MessageThread).where(or_(*cond)).order_by(MessageThread.last_message_at.desc()).limit(100)):
        side = "user" if th.user_id == ctx.user.id else "tutor"
        out.append(_thread_out(db, th, side))  # type: ignore[arg-type]
    return out


@router.get("/messages/unread")
def unread_count(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    return {"count": sum(th.unread for th in my_threads(ctx, db))}


class StartIn(StrictModel):
    body: str = Field(min_length=1, max_length=MAX_LEN)
    child_id: str | None = None   # a parent writing about a linked child


@router.post("/tutors/{tutor_id}/messages", response_model=ThreadDetail, status_code=status.HTTP_201_CREATED)
def write_to_tutor(tutor_id: str, body: StartIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    """Start a conversation with a tutor, or add to the one you already have."""
    _no_children(db, ctx.user)
    t = db.get(TutorProfile, tutor_id)
    if t is None or t.status != "approved":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutor not found.")
    if t.user_id == ctx.user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You can't message yourself.")
    if body.child_id:
        family.active_link(db, ctx.user.id, body.child_id)
        if not t.minors_cleared:
            raise HTTPException(status.HTTP_409_CONFLICT, "This tutor doesn't teach students under 18.")
    text = _clean(body.body)
    _rate(ctx.user.id)
    th = db.scalar(select(MessageThread).where(MessageThread.tutor_profile_id == t.id, MessageThread.user_id == ctx.user.id,
                                               MessageThread.child_user_id.is_(None) if body.child_id is None else MessageThread.child_user_id == body.child_id))
    if th is None:
        if not limiter.hit(f"msg-new:{ctx.user.id}", 10, 86400):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You started many conversations today. Please try again tomorrow.")
        th = MessageThread(tutor_profile_id=t.id, user_id=ctx.user.id, child_user_id=body.child_id)
        db.add(th)
        db.flush()
        audit.record(db, "message.thread_started", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
    elif th.blocked_by is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This conversation is closed.")
    _post(db, th, "user", ctx.user, text)
    return _detail(db, th, "user")


def _mine(db: Session, thread_id: str, user_id: str) -> tuple[MessageThread, Literal["user", "tutor"]]:
    th = db.get(MessageThread, thread_id)
    side = _side(db, th, user_id) if th else None
    if th is None or side is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    return th, side


def _detail(db: Session, th: MessageThread, side: Literal["user", "tutor"], viewer_side: str | None = None) -> ThreadDetail:
    msgs = db.scalars(select(TutorMessage).where(TutorMessage.thread_id == th.id).order_by(TutorMessage.created_at.desc()).limit(200)).all()
    me = viewer_side if viewer_side is not None else side
    return ThreadDetail(**_thread_out(db, th, side).model_dump(),
                        messages=[MessageOut(id=m.id, mine=m.sender == me, sender=m.sender, body=m.body, created_at=as_utc(m.created_at)) for m in reversed(msgs)])  # type: ignore[arg-type]


@router.get("/messages/{thread_id}", response_model=ThreadDetail)
def read_thread(thread_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    th, side = _mine(db, thread_id, ctx.user.id)
    if side == "user":
        th.user_read_at = utcnow()
    else:
        th.tutor_read_at = utcnow()
    db.commit()
    return _detail(db, th, side)


class SendIn(StrictModel):
    body: str = Field(min_length=1, max_length=MAX_LEN)


@router.post("/messages/{thread_id}", response_model=ThreadDetail, status_code=status.HTTP_201_CREATED)
def reply(thread_id: str, body: SendIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    th, side = _mine(db, thread_id, ctx.user.id)
    if side == "user":
        _no_children(db, ctx.user)
    if th.blocked_by is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This conversation is closed.")
    t = db.get(TutorProfile, th.tutor_profile_id)
    if t is None or t.status != "approved":
        raise HTTPException(status.HTTP_409_CONFLICT, "This tutor can't take messages right now.")
    text = _clean(body.body)
    _rate(ctx.user.id)
    _post(db, th, side, ctx.user, text)
    return _detail(db, th, side)


@router.post("/messages/{thread_id}/block", response_model=ThreadDetail)
def block(thread_id: str, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    th, side = _mine(db, thread_id, ctx.user.id)
    if th.blocked_by is None:
        th.blocked_by = side
        audit.record(db, "message.blocked", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
        db.commit()
    return _detail(db, th, side)


@router.post("/messages/{thread_id}/unblock", response_model=ThreadDetail)
def unblock(thread_id: str, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    th, side = _mine(db, thread_id, ctx.user.id)
    if th.blocked_by != side:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only the person who closed this conversation can open it again.")
    th.blocked_by = None
    audit.record(db, "message.unblocked", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
    db.commit()
    return _detail(db, th, side)


class ReportIn(StrictModel):
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/messages/{thread_id}/report", response_model=ThreadDetail)
def report(thread_id: str, body: ReportIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ThreadDetail:
    """Ask our team to look. The conversation is closed at the same time, so nothing more can be sent."""
    th, side = _mine(db, thread_id, ctx.user.id)
    th.reported_at, th.reported_by, th.report_reason = utcnow(), side, body.reason.strip()
    th.blocked_by = th.blocked_by or side
    audit.record(db, "message.reported", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
    db.commit()
    return _detail(db, th, side)


# --- Our team: reported conversations only -------------------------------------------------------
class AdminThreadOut(ThreadOut):
    user_name: str
    reported_by: str | None
    report_reason: str
    reported_at: datetime | None


def _admin_out(db: Session, th: MessageThread) -> AdminThreadOut:
    u = db.get(User, th.user_id)
    base = _thread_out(db, th, "tutor")
    return AdminThreadOut(**base.model_dump(), user_name=u.profile.full_name if u and u.profile else "", reported_by=th.reported_by,
                          report_reason=th.report_reason, reported_at=as_utc(th.reported_at) if th.reported_at else None)


@router.get("/admin/messages/reported", response_model=list[AdminThreadOut])
def reported(open_only: bool = Query(default=True), ctx: AuthContext = Depends(require_permission("moderation:manage")),
             db: Session = Depends(get_db)) -> list[AdminThreadOut]:
    stmt = select(MessageThread).where(MessageThread.reported_at.is_not(None)).order_by(MessageThread.reported_at.desc()).limit(100)
    if open_only:
        stmt = stmt.where(or_(MessageThread.blocked_by.is_(None), MessageThread.blocked_by != "admin"))  # not decided yet
    return [_admin_out(db, th) for th in db.scalars(stmt)]


class AdminDetail(AdminThreadOut):
    messages: list[MessageOut]


@router.get("/admin/messages/{thread_id}", response_model=AdminDetail)
def admin_read(thread_id: str, request: Request, ctx: AuthContext = Depends(require_permission("moderation:manage")), db: Session = Depends(get_db)) -> AdminDetail:
    th = db.get(MessageThread, thread_id)
    if th is None or th.reported_at is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    audit.record(db, "message.admin_read", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
    db.commit()
    d = _detail(db, th, "tutor", viewer_side="none")
    return AdminDetail(**_admin_out(db, th).model_dump(), messages=d.messages)


class DecideIn(StrictModel):
    action: Literal["close", "reopen"]


@router.post("/admin/messages/{thread_id}", response_model=AdminThreadOut)
def admin_decide(thread_id: str, body: DecideIn, request: Request, ctx: AuthContext = Depends(require_permission("moderation:manage")),
                 db: Session = Depends(get_db)) -> AdminThreadOut:
    """close: nobody can write any more. reopen: the report is cleared and both sides can write again."""
    th = db.get(MessageThread, thread_id)
    if th is None or th.reported_at is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    if body.action == "close":
        th.blocked_by = "admin"
    else:
        th.blocked_by, th.reported_at, th.reported_by, th.report_reason = None, None, None, ""
    audit.record(db, f"message.admin_{body.action}", actor_user_id=ctx.user.id, target_type="message_thread", target_id=th.id, request=request)
    db.commit()
    return _admin_out(db, th)
