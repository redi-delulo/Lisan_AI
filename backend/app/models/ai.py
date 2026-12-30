from __future__ import annotations

from datetime import datetime
from typing import Any

from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin, utcnow


class AIConversation(IdMixin, TimestampMixin, Base):
    __tablename__ = "ai_conversations"
    __table_args__ = (Index("ix_ai_conversations_user_updated", "user_id", "updated_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(120), default="New conversation", nullable=False)
    learning_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    explanation_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="beginner", nullable=False)


class AIMessage(IdMixin, Base):
    __tablename__ = "ai_messages"
    __table_args__ = (Index("ix_ai_messages_conversation_created", "conversation_id", "created_at"), Index("ix_ai_messages_created", "created_at"))

    conversation_id: Mapped[str] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Validated structured feedback (correction, explanation, tip, ...) for assistant turns.
    feedback: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIUsageRecord(IdMixin, Base):
    """One row per provider call (successful or failed) for cost and abuse monitoring."""

    __tablename__ = "ai_usage_records"
    __table_args__ = (Index("ix_ai_usage_user_created", "user_id", "created_at"), Index("ix_ai_usage_created", "created_at"))

    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    workload: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # ok | error
    error_code: Mapped[str | None] = mapped_column(String(64))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    # Estimated cost in USD from the admin-entered prices at the time of the call.
    cost_estimate_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIProviderConfig(IdMixin, TimestampMixin, Base):
    """Admin-managed settings for one AI provider. API keys are NOT stored here (env only)."""

    __tablename__ = "ai_providers"

    key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)  # gemini | groq | openrouter | openai
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)  # lower = tried first
    # Model per workload; empty = the environment default for this provider.
    model_chat: Mapped[str | None] = mapped_column(String(120))
    model_practice: Mapped[str | None] = mapped_column(String(120))
    # Must be switched on deliberately after checking the provider's terms allow users under 18.
    allow_minor_users: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    daily_request_limit: Mapped[int | None] = mapped_column(Integer)
    monthly_token_budget: Mapped[int | None] = mapped_column(Integer)
    input_cost_per_mtok: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0"), nullable=False)
    output_cost_per_mtok: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0"), nullable=False)
    notes: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class AIPracticeItem(IdMixin, Base):
    """An AI-generated practice item. The correct answer stays on the server until the student answers."""

    __tablename__ = "ai_practice_items"
    __table_args__ = (Index("ix_ai_practice_items_user_created", "user_id", "created_at"), Index("ix_ai_practice_items_created", "created_at"))

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # vocabulary | grammar | listening
    language: Mapped[str] = mapped_column(String(16), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)  # what the student sees
    answer: Mapped[str | None] = mapped_column(String(300))  # grammar only; never sent before answering
    student_answer: Mapped[str | None] = mapped_column(String(300))
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
