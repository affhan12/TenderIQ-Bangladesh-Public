from __future__ import annotations

from pydantic import EmailStr, Field, field_validator

from app.domain.constants import COMPANY_TYPES

from .common import CamelModel, IdStr, UtcDateTime


def _password_rules(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Use at least 8 characters.")
    if len(v) > 128:
        raise ValueError("Use at most 128 characters.")
    if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
        raise ValueError("Include at least one letter and one number.")
    return v


class LoginRequest(CamelModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(CamelModel):
    legal_name: str = Field(min_length=3, max_length=255)
    company_type: str
    district: str = Field(min_length=2, max_length=64)
    email: EmailStr
    password: str

    @field_validator("company_type")
    @classmethod
    def _company_type(cls, v: str) -> str:
        if v not in COMPANY_TYPES:
            raise ValueError(f"Must be one of: {', '.join(COMPANY_TYPES)}")
        return v

    @field_validator("legal_name", "district")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Required.")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        return _password_rules(v)


class ChangePasswordRequest(CamelModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _new_password(cls, v: str) -> str:
        return _password_rules(v)


class UserOut(CamelModel):
    id: IdStr
    email: str
    role: str
    company_id: IdStr | None
    is_active: bool
    created_at: UtcDateTime
    #: Company users must confirm their e-mail with a code (administrators are always verified).
    email_verified: bool = True


class VerifyEmailRequest(CamelModel):
    code: str = Field(pattern=r"^\s*\d{6}\s*$")


class ForgotPasswordRequest(CamelModel):
    email: EmailStr


class ResetPasswordRequest(CamelModel):
    email: EmailStr
    code: str = Field(pattern=r"^\s*\d{6}\s*$")
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _new_password(cls, v: str) -> str:
        return _password_rules(v)
