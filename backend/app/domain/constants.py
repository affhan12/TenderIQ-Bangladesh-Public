"""Shared vocabularies used across the backend and the frontend contract."""

from __future__ import annotations

from enum import StrEnum

# The 10 domains of the original dataset, in the label order of domain_labels.json of the released model.
MODEL_DOMAINS: tuple[str, ...] = (
    "Construction & Civil Works",
    "Electrical & Power Equipment",
    "Hardware",
    "IT Services",
    "Industrial Machinery",
    "Medical Equipment",
    "Office Equipment & Furniture",
    "Pharmaceuticals & Medical Supplies",
    "Software",
    "Vehicles & Transportation",
)

#: Domains added on 2026-12-06 for scraped tenders outside the original 10 (keyword rules only; the released
#: model does not know them). Keyword lists: "additions" in app/domain/domain_keywords.json.
NEW_DOMAINS: tuple[str, ...] = (
    "Food & Dietary Supplies",
    "Agriculture & Livestock",
    "Water Supply & Sanitation",
    "Laboratory & Scientific Equipment",
    "Cleaning, Laundry & Facility Services",
    "Consultancy & Professional Services",
    "Education, Training & Sports",
    "Clothing, Uniforms & Textiles",
    "Printing & Publications",
)

#: Every domain a tender or company can have.
DOMAINS: tuple[str, ...] = MODEL_DOMAINS + NEW_DOMAINS

#: Domains covered by preliminary eligibility matching. Until 2026-12-06 only IT Services and Software;
#: since then every domain (the requirement checks are not domain-specific; "similar contract" compares
#: the company's projects in the tender's own domains). A tender without a domain cannot be matched.
MATCHING_DOMAINS: frozenset[str] = frozenset(DOMAINS)



class UserRole(StrEnum):
    COMPANY_USER = "company_user"
    ADMIN = "admin"


class DomainSource(StrEnum):
    PORTAL = "portal"  # collection label: domain whose keyword search returned the record (name kept for compatibility)
    MODEL = "model"  # suggestion from the TF-IDF + LinearSVC model
    ADMIN = "admin"  # administrator correction (overrides collection labels for filtering/matching)
    RULE = "rule"  # keyword-rule label of a tender collected by the daily scraper (app/domain/keyword_rules.py)


class ScrapeRunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class RequirementSetStatus(StrEnum):
    NO_DOCUMENT = "no_document"
    EXTRACTING = "extracting"
    PENDING_REVIEW = "pending_review"
    COMPLETE = "complete"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"


class RequirementType(StrEnum):
    EXPERIENCE_YEARS = "experience_years"
    SIMILAR_CONTRACT = "similar_contract"
    TURNOVER = "turnover"
    LIQUID_ASSETS = "liquid_assets"
    TRADE_LICENCE = "trade_licence"
    TAX_CERTIFICATE = "tax_certificate"
    VAT_REGISTRATION = "vat_registration"
    CERTIFICATION = "certification"


MONEY_REQUIREMENTS = frozenset({RequirementType.SIMILAR_CONTRACT, RequirementType.TURNOVER, RequirementType.LIQUID_ASSETS})
CREDENTIAL_REQUIREMENTS = frozenset({RequirementType.TRADE_LICENCE, RequirementType.TAX_CERTIFICATE, RequirementType.VAT_REGISTRATION, RequirementType.CERTIFICATION})


class ReviewStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    EDITED = "edited"  # edited and approved by an administrator
    REJECTED = "rejected"


REVIEWED_STATUSES = frozenset({ReviewStatus.APPROVED, ReviewStatus.EDITED})


class MatchLabel(StrEnum):
    RELEVANT = "relevant"
    POSSIBLY_RELEVANT = "possibly_relevant"
    NOT_ELIGIBLE = "not_eligible"


class CheckOutcome(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    MISSING = "missing"
    UNVERIFIED = "unverified"


class EvidenceQuality(StrEnum):
    """How strong the company-side evidence for a check is.

    ``proof_verified`` is reserved: the MVP has no administrator verification of
    company documents, so it is never produced.
    """

    NONE = "none"
    SELF_REPORTED = "self_reported"
    PROOF_UPLOADED = "proof_uploaded"


class TrackingStatus(StrEnum):
    SAVED = "saved"
    PREPARING = "preparing"
    SUBMITTED = "submitted"
    WON = "won"
    LOST = "lost"


class CredentialType(StrEnum):
    TRADE_LICENCE = "trade_licence"
    TAX_CERTIFICATE = "tax_certificate"
    VAT_REGISTRATION = "vat_registration"
    CERTIFICATION = "certification"


class FilePurpose(StrEnum):
    TRADE_LICENCE = "trade_licence"
    TAX_CERTIFICATE = "tax_certificate"
    VAT_REGISTRATION = "vat_registration"
    CERTIFICATION = "certification"
    FINANCIAL_STATEMENT = "financial_statement"
    EXPERIENCE_CERTIFICATE = "experience_certificate"
    OTHER = "other"


#: Uploading a document with this purpose marks credentials of the matching type as "uploaded".
CREDENTIAL_FOR_PURPOSE: dict[FilePurpose, CredentialType] = {
    FilePurpose.TRADE_LICENCE: CredentialType.TRADE_LICENCE,
    FilePurpose.TAX_CERTIFICATE: CredentialType.TAX_CERTIFICATE,
    FilePurpose.VAT_REGISTRATION: CredentialType.VAT_REGISTRATION,
    FilePurpose.CERTIFICATION: CredentialType.CERTIFICATION,
}


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class JobType(StrEnum):
    PDF_EXTRACTION = "pdf_extraction"


COMPANY_TYPES = (
    "Proprietorship",
    "Partnership",
    "Private Limited Company",
    "Public Limited Company",
    "Joint Venture",
)
