from app.core.db import Base

from .catalog import KV, Company, Job, JobSkill, Sponsor
from .engagement import (
    EmailOutbox,
    JobChatMessage,
    JobCv,
    JobEvent,
    JobScore,
    JobTask,
    Notification,
    SavedSearch,
    Task,
    UserCv,
    UserCvDraft,
    UserDoc,
    UserJob,
)
from .mail import MailAccount, MailEvent, UserAiSettings, UserRr
from .outreach import UserOutreach
from .user import AuthToken, RefreshToken, User

__all__ = [
    "Base",
    "User",
    "RefreshToken",
    "AuthToken",
    "Company",
    "Job",
    "JobSkill",
    "Sponsor",
    "KV",
    "UserJob",
    "SavedSearch",
    "Notification",
    "EmailOutbox",
    "Task",
    "JobEvent",
    "UserCvDraft",
    "UserCv",
    "UserDoc",
    "JobScore",
    "JobCv",
    "JobChatMessage",
    "JobTask",
    "UserAiSettings",
    "MailAccount",
    "MailEvent",
    "UserRr",
    "UserOutreach",
]
