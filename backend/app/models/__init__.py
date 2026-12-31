"""SQLAlchemy models. Import everything here so Alembic sees all tables."""
from app.models.base import Base
from app.models.user import AuthToken, Profile, User, UserSession
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.audit import AuditLog
from app.models.ai import AIConversation, AIMessage, AIPracticeItem, AIProviderConfig, AIUsageRecord
from app.models.family import ParentChildLink, ParentControls, StudentProfile
from app.models.school import Chapter, Curriculum, DocumentChunk, Grade, GradeSubject, Lesson, StoredFile, Subject, Textbook, TextbookVersion
from app.models.exams import Assessment, AssessmentQuestion, Attempt, AttemptAnswer, Question
from app.models.marketplace import (
    AvailabilityExtra, AvailabilitySlot, Booking, CalendarFeed, LessonFile, Referral, ReferralCode, LessonHomework, LessonHomeworkSubmission, LessonDispute, GroupWaitlist, LessonNote, Certificate, TutorMonthlyReport, RescheduleRequest, StudyPlan, FavouriteTutor, GroupLesson, LessonJoin, LessonPackage, LessonReport, TutorDocument, TutorMessage, TutorProfile, TutorReview, TutorTimeOff, MessageThread,
)
from app.models.payments import DiscountCode, GiftCard, Payment, Payout, PayoutAccount
from app.models.membership import Plan, Subscription
from app.models.moderation import Report
from app.models.achievement import OfflineStudyDay, UserBadge
from app.models.notice import Notice
from app.models.push import PushDevice
from app.models.ops import JobRun
from app.models.classroom import ClassAnnouncement, ClassMember, Classroom, Duel, DuelTurn, Homework
from app.models.competition import Competition, CompetitionEntry
from app.models.siltigna import ContentSource, SiltignaEntry, SiltignaReviewRecord, SiltignaSuggestion

__all__ = [
    "Base",
    "AvailabilityExtra",
    "LessonFile",
    "Referral",
    "ReferralCode",
    "LessonHomework",
    "LessonDispute",
    "LessonNote",
    "TutorMonthlyReport",
    "ReviewCard",
    "LearningGoal",
    "PlacementTest",
    "ClassAnnouncement",
    "Duel",
    "DuelTurn",
    "StreakFreeze",
    "Certificate",
    "GroupWaitlist",
    "LessonHomeworkSubmission",
    "RescheduleRequest",
    "StudyPlan",
    "GroupLesson",
    "MessageThread",
    "TutorMessage",
    "CalendarFeed",
    "DiscountCode",
    "GiftCard",
    "UserBadge",
    "OfflineStudyDay",
    "Notice",
    "Classroom",
    "ClassMember",
    "Homework",
    "Competition",
    "CompetitionEntry",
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
    "ContentSource",
    "SiltignaEntry",
    "SiltignaReviewRecord",
    "SiltignaSuggestion",
    "Curriculum",
    "Grade",
    "Subject",
    "GradeSubject",
    "StoredFile",
    "Textbook",
    "TextbookVersion",
    "Chapter",
    "Lesson",
    "DocumentChunk",
    "Question",
    "Assessment",
    "AssessmentQuestion",
    "Attempt",
    "AttemptAnswer",
    "TutorProfile",
    "TutorDocument",
    "AvailabilitySlot",
    "Booking",
    "TutorReview",
    "TutorTimeOff",
    "FavouriteTutor",
    "LessonPackage",
    "LessonJoin",
    "LessonReport",
    "Payment",
    "PayoutAccount",
    "Payout",
    "Plan",
    "Subscription",
    "Report",
]
from app.models.reviews import ReviewCard  # noqa: E402
from app.models.goals import LearningGoal, StreakFreeze  # noqa: E402
from app.models.placement import PlacementTest  # noqa: E402
