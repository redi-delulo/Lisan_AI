"""AI tutor conversations. A user can only see and write to their own conversations."""
from __future__ import annotations

from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import ChatTurn
from app.ai.registry import DbProviderSelector, ProviderSelector
from app.ai.tutor import SUPPORTED_TUTOR_LANGUAGES, TutorUnavailable, generate_reply, system_prompt
from app.api.schemas import ConversationCreateIn, ConversationOut, MessageIn, MessageOut
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.ai import AIConversation, AIMessage
from app.models.base import utcnow
from app.rbac.deps import AuthContext, optional_auth, require_permission
from app.services.ai_quota import ai_uses_since
from app.siltigna.service import mentions_siltigna, published_count, retrieve
from app.services.family import enforce_child_ai_access, is_minor

router = APIRouter(prefix="/ai", tags=["ai-tutor"])
HISTORY_TURNS = 20


def get_selector() -> ProviderSelector:
    """Chooses providers from admin settings. Overridden in tests with StaticSelector."""
    return DbProviderSelector()


MINOR_NO_PROVIDER = "The AI tutor is not available yet for students under 18. We are making sure our AI services are approved for young learners."


def _verified_chat_user(ctx: AuthContext = Depends(require_permission("ai:chat"))) -> AuthContext:
    # Verified email protects provider budgets from throwaway accounts. Children
    # created by a guardian have no email; the guardian's consent covers them.
    if ctx.user.email_verified_at is None and ctx.user.email is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email to use the AI tutor.")
    return ctx


def _own_conversation(db: Session, conversation_id: str, user_id: str) -> AIConversation:
    conv = db.get(AIConversation, conversation_id)
    # 404 (not 403) for other users' conversations: don't reveal they exist.
    if conv is None or conv.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    return conv


def _conv_out(c: AIConversation) -> ConversationOut:
    return ConversationOut(id=c.id, title=c.title, learning_language=c.learning_language, explanation_language=c.explanation_language, level=c.level, created_at=c.created_at, updated_at=c.updated_at)


def _msg_out(m: AIMessage) -> MessageOut:
    return MessageOut(id=m.id, role=m.role, content=m.content, feedback=m.feedback, created_at=m.created_at)


@router.get("/status")
def ai_status(
    ctx: AuthContext | None = Depends(optional_auth),
    selector: ProviderSelector = Depends(get_selector),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Whether an AI provider can serve this user right now. Reveals no provider names or keys."""
    minor = bool(ctx and is_minor(db, ctx.user.id))
    return {"available": bool(selector.select(db, minor=minor, workload="tutor_chat"))}


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(body: ConversationCreateIn, ctx: AuthContext = Depends(_verified_chat_user), db: Session = Depends(get_db)) -> ConversationOut:
    siltigna_ready = published_count(db) > 0
    for lang in (body.learning_language, body.explanation_language):
        if lang not in SUPPORTED_TUTOR_LANGUAGES and not (lang == "sil" and siltigna_ready):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Siltigna tutoring is not available yet. It will open after the Siltigna dictionary is licensed and reviewed.",
            )
    enforce_child_ai_access(db, ctx.user, sending=False)
    conv = AIConversation(
        user_id=ctx.user.id,
        title=body.title or "New conversation",
        learning_language=body.learning_language,
        explanation_language=body.explanation_language,
        level=body.level,
    )
    db.add(conv)
    db.commit()
    return _conv_out(conv)


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    limit: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(require_permission("ai:chat")),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    rows = db.scalars(
        select(AIConversation).where(AIConversation.user_id == ctx.user.id).order_by(AIConversation.updated_at.desc()).limit(limit)
    )
    return [_conv_out(c) for c in rows]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(conversation_id: str, ctx: AuthContext = Depends(require_permission("ai:chat")), db: Session = Depends(get_db)) -> list[MessageOut]:
    conv = _own_conversation(db, conversation_id, ctx.user.id)
    rows = db.scalars(select(AIMessage).where(AIMessage.conversation_id == conv.id).order_by(AIMessage.created_at, AIMessage.id))
    return [_msg_out(m) for m in rows]


@router.post("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def send_message(
    conversation_id: str,
    body: MessageIn,
    request: Request,
    ctx: AuthContext = Depends(_verified_chat_user),
    db: Session = Depends(get_db),
    selector: ProviderSelector = Depends(get_selector),
) -> list[MessageOut]:
    settings = get_settings()
    conv = _own_conversation(db, conversation_id, ctx.user.id)
    enforce_child_ai_access(db, ctx.user, sending=True)
    content = body.content.strip()
    if len(content) > settings.ai_max_input_chars:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Please keep messages under {settings.ai_max_input_chars} characters.")

    if not limiter.hit(f"ai:min:{ctx.user.id}", settings.ai_messages_per_minute, 60):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You are sending messages very fast. Please wait a moment.")
    day_start = datetime.combine(utcnow().date(), time.min, tzinfo=timezone.utc)
    sent_today = ai_uses_since(db, ctx.user.id, day_start)
    if sent_today >= settings.ai_messages_per_day:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have reached today's AI practice limit. Please come back tomorrow.")

    history = db.scalars(
        select(AIMessage).where(AIMessage.conversation_id == conv.id).order_by(AIMessage.created_at.desc(), AIMessage.id.desc()).limit(HISTORY_TURNS)
    ).all()
    turns = [ChatTurn(m.role, m.content) for m in reversed(history)] + [ChatTurn("user", content)]

    # Retrieval-augmented answers for Siltigna: only approved, licensed entries are offered to the model.
    refs: dict[str, object] = {}
    references = None
    if "sil" in (conv.learning_language, conv.explanation_language) or mentions_siltigna(content):
        entries = retrieve(db, content)
        refs = {f"S{i + 1}": e for i, e in enumerate(entries)}
        references = [(label, e.siltigna_text, e.amharic_text) for label, e in refs.items()]

    minor = is_minor(db, ctx.user.id)
    providers = selector.select(db, minor=minor, workload="tutor_chat")
    if not providers and minor:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MINOR_NO_PROVIDER)
    try:
        reply, provider = generate_reply(
            db, providers, user_id=ctx.user.id,
            system=system_prompt(conv.learning_language, conv.explanation_language, conv.level, references),
            turns=turns,
        )
    except TutorUnavailable:
        db.commit()  # keep the usage/error records
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The AI tutor is not available right now. Please try again in a few minutes.") from None

    user_msg = AIMessage(conversation_id=conv.id, role="user", content=content)
    db.add(user_msg)
    db.flush()
    assistant_msg = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply.reply,
        feedback={
            **reply.model_dump(exclude={"reply", "sources"}),
            # Only citations of references we actually supplied are kept and shown.
            "sources": [
                {"label": lbl, "entry_id": refs[lbl].id, "siltigna": refs[lbl].siltigna_text, "amharic": refs[lbl].amharic_text,  # type: ignore[attr-defined]
                 "source_ref": refs[lbl].source_ref}  # type: ignore[attr-defined]
                for lbl in dict.fromkeys(reply.sources) if lbl in refs
            ],
        },
        provider=provider.name,
        model=provider.model,
        created_at=utcnow(),
    )
    db.add(assistant_msg)
    if conv.title == "New conversation":
        conv.title = content[:60]
    conv.updated_at = utcnow()
    db.commit()
    return [_msg_out(user_msg), _msg_out(assistant_msg)]
