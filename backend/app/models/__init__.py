"""Import every model so `Base.metadata` is complete (Alembic, tests)."""

from app.models.application import Application, ApplicationEvent, SavedAnswer
from app.models.coding import CodingProfile, CodingSnapshot
from app.models.contact import CompanyContact, ContactOptOut
from app.models.email_log import EmailLog
from app.models.feedback import Feedback
from app.models.job import CompanyBoard, HarvestRun, Job, SourceState
from app.models.match import Match, MatchRun, TailoredResume
from app.models.outreach import Outreach
from app.models.profile import Preferences, Profile
from app.models.referral import ReferralLead
from app.models.resume import Resume
from app.models.review import PlatformReview, ReviewHelpfulVote
from app.models.settings import UserSettings
from app.models.signal import CompanySignal
from app.models.support import SupportAction
from app.models.token import PersonalToken
from app.models.user import EmailOTP, User
from app.models.watch import AlertLog, BoardSuggestion, CompanyOpening, ProgramReminder, Watch

__all__ = [
    "AlertLog",
    "Feedback",
    "Application",
    "ApplicationEvent",
    "BoardSuggestion",
    "CodingProfile",
    "CodingSnapshot",
    "CompanyOpening",
    "CompanySignal",
    "CompanyBoard",
    "CompanyContact",
    "ContactOptOut",
    "EmailLog",
    "HarvestRun",
    "Job",
    "Match",
    "PersonalToken",
    "MatchRun",
    "Outreach",
    "PlatformReview",
    "ReferralLead",
    "TailoredResume",
    "SourceState",
    "EmailOTP",
    "Preferences",
    "ProgramReminder",
    "Profile",
    "Resume",
    "ReviewHelpfulVote",
    "SavedAnswer",
    "SupportAction",
    "User",
    "UserSettings",
    "Watch",
]
