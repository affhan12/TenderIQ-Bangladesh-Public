from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.domain.constants import COMPANY_TYPES, DOMAINS, CredentialType

from .common import CamelModel, IdStr, UtcDateTime

_FY_RE = re.compile(r"^(\d{4})-(\d{2})$")


class CompanyProjectIn(CamelModel):
    title: str = Field(min_length=2, max_length=255)
    domain_id: str
    contract_value_bdt: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    end_date: date

    @field_validator("domain_id")
    @classmethod
    def _domain(cls, v: str) -> str:
        if v not in DOMAINS:
            raise ValueError("Unknown domain.")
        return v

    @field_validator("end_date")
    @classmethod
    def _past(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Use the completion date of a finished contract.")
        return v


class CompanyProjectOut(CamelModel):
    id: IdStr
    title: str
    domain_id: str
    contract_value_bdt: float
    end_date: date


class CompanyFinancialIn(CamelModel):
    fiscal_year: str
    turnover_bdt: Decimal = Field(ge=0, max_digits=16, decimal_places=2)
    liquid_assets_bdt: Decimal = Field(ge=0, max_digits=16, decimal_places=2)

    @field_validator("fiscal_year")
    @classmethod
    def _fy(cls, v: str) -> str:
        m = _FY_RE.match(v.strip())
        if not m or (int(m.group(1)) + 1) % 100 != int(m.group(2)):
            raise ValueError("Use the format YYYY-YY, e.g. 2024-25.")
        return v.strip()


class CompanyFinancialOut(CamelModel):
    id: IdStr
    fiscal_year: str
    turnover_bdt: float
    liquid_assets_bdt: float
    data_status: str


class CompanyCredentialIn(CamelModel):
    credential_type: CredentialType
    name: str = Field(min_length=2, max_length=255)
    issue_date: date
    expiry_date: date | None = None

    @model_validator(mode="after")
    def _dates(self) -> CompanyCredentialIn:
        if self.expiry_date and self.expiry_date <= self.issue_date:
            raise ValueError("Expiry must be after the issue date.")
        return self


class CompanyCredentialOut(CamelModel):
    id: IdStr
    credential_type: str
    name: str
    issue_date: date
    expiry_date: date | None
    #: "uploaded" when a document of the matching type is uploaded (not independently verified).
    proof_status: str


class CompanyDetailsUpdate(CamelModel):
    legal_name: str = Field(min_length=3, max_length=255)
    company_type: str
    district: str = Field(min_length=2, max_length=64)
    year_established: int = Field(ge=1950)
    domains: list[str] = Field(min_length=1)

    @field_validator("company_type")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in COMPANY_TYPES:
            raise ValueError("Unknown company type.")
        return v

    @field_validator("year_established")
    @classmethod
    def _year(cls, v: int) -> int:
        if v > date.today().year:
            raise ValueError("Year cannot be in the future.")
        return v

    @field_validator("domains")
    @classmethod
    def _domains(cls, v: list[str]) -> list[str]:
        unknown = [d for d in v if d not in DOMAINS]
        if unknown:
            raise ValueError(f"Unknown domains: {', '.join(unknown)}")
        return sorted(set(v))


class CompanyOut(CamelModel):
    id: IdStr
    legal_name: str
    company_type: str
    district: str
    year_established: int | None
    profile_status: str
    domains: list[str]
    projects: list[CompanyProjectOut]
    financials: list[CompanyFinancialOut]
    credentials: list[CompanyCredentialOut]
    verification: CompanyVerificationOut | None = None


class CompanyFileOut(CamelModel):
    id: IdStr
    file_purpose: str
    file_name: str
    size_bytes: int
    content_type: str
    uploaded_at: UtcDateTime
    #: Administrator review: pending / approved / rejected (with a note when rejected).
    review_status: str = "pending"
    review_note: str | None = None
    reviewed_at: UtcDateTime | None = None


class RequiredDocumentState(CamelModel):
    purpose: str
    label: str
    #: missing / pending / approved / rejected (state of the newest document of this type).
    state: str
    note: str | None = None


class CompanyVerificationOut(CamelModel):
    #: unverified (documents missing) / pending (waiting for the administrator) / verified / rejected.
    status: str
    required: list[RequiredDocumentState]
    message: str


class CompanyVerificationRow(CamelModel):
    company_id: IdStr
    legal_name: str
    company_type: str
    district: str
    email: str | None
    registered_at: UtcDateTime
    verification: CompanyVerificationOut
    documents: list[CompanyFileOut]


class DocumentReviewIn(CamelModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=500)
