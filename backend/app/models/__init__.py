"""SQLAlchemy models. Import everything here so Alembic sees all tables."""
from app.models.base import Base
from app.models.user import AuthToken, Profile, User, UserSession
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.audit import AuditLog
from app.models.ai import AIConversation, AIMessage, AIPracticeItem, AIProviderConfig, AIUsageRecord
from app.models.family import ParentChildLink, ParentControls, StudentProfile

__all__ = [
    "Base",
    "User",
    "Profile",
    "UserSession",
    "AuthToken",
    "Role",
    "Permission",
    "RolePermission",
    "UserRole",
    "AuditLog",
    "AIConversation",
    "AIMessage",
    "AIUsageRecord",
    "AIProviderConfig",
    "AIPracticeItem",
    "StudentProfile",
    "ParentChildLink",
    "ParentControls",
]
