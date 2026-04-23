"""模型导出。

集中导入所有模型，保证 Flask-Migrate 能够正确识别元数据。
"""

from app.models.admin_user import AdminUser
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.content_modules import FaqItem, HomeSection, ImportantDate, OrganizerUnit, Topic, TravelInfo
from app.models.email_verification import EmailVerificationCode
from app.models.registration import Registration
from app.models.schedule_item import ScheduleItem
from app.models.submission import Submission, SubmissionFile
from app.models.user_account import UserAccount

__all__ = [
    "AdminUser",
    "Announcement",
    "AuditLog",
    "EmailVerificationCode",
    "FaqItem",
    "HomeSection",
    "ImportantDate",
    "OrganizerUnit",
    "Registration",
    "ScheduleItem",
    "Submission",
    "SubmissionFile",
    "Topic",
    "TravelInfo",
    "UserAccount",
]
