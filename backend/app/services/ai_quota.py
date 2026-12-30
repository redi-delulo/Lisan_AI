"""Counting a student's AI uses (tutor messages + practice sets) for daily limits."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai import AIConversation, AIMessage, AIPracticeItem


def ai_uses_since(db: Session, user_id: str, since: datetime) -> int:
    messages = db.scalar(
        select(func.count(AIMessage.id))
        .join(AIConversation, AIConversation.id == AIMessage.conversation_id)
        .where(AIConversation.user_id == user_id, AIMessage.role == "user", AIMessage.created_at >= since)
    ) or 0
    practice = db.scalar(
        select(func.count(AIPracticeItem.id)).where(AIPracticeItem.user_id == user_id, AIPracticeItem.created_at >= since)
    ) or 0
    return int(messages) + int(practice)
