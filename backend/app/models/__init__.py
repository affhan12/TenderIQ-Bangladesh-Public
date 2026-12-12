"""SQLAlchemy models. Importing this package registers every table on ``Base.metadata``."""

from .award import ContractAward
from .base import Base
from .chat import ChatMessage
from .engagement import CompanyRequirementReview, LabelAudit, NotificationLog, ReviewRequest
from .company import Company, CompanyCredential, CompanyDocument, CompanyDomain, CompanyFinancial, CompanyProject
from .job import Activity, Job
from .matching import TenderMatch, TenderMatchCheck
from .scrape import ScrapeRun
from .tender import ImportBatch, Tender, TenderDocument, TenderDocumentPage, TenderDomain, TenderRequirement, TenderSourceRecord
from .tracking import TrackedTender
from .user import EmailOtp, LoginAttempt, RefreshToken, User

__all__ = [
    "Activity",
    "Base",
    "ChatMessage",
    "Company",
    "CompanyCredential",
    "CompanyDocument",
    "CompanyDomain",
    "CompanyFinancial",
    "CompanyProject",
    "CompanyRequirementReview",
    "EmailOtp",
    "ContractAward",
    "ImportBatch",
    "Job",
    "LabelAudit",
    "LoginAttempt",
    "NotificationLog",
    "RefreshToken",
    "ReviewRequest",
    "ScrapeRun",
    "Tender",
    "TenderDocument",
    "TenderDocumentPage",
    "TenderDomain",
    "TenderMatch",
    "TenderMatchCheck",
    "TenderRequirement",
    "TenderSourceRecord",
    "TrackedTender",
    "User",
]
