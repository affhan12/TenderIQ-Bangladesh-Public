"""Shared FastAPI dependencies: settings, database session, current user and role guards."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.tokens import InvalidTokenError, decode_access_token
from app.domain.constants import UserRole
from app.models import Company, User
from app.services.storage import LocalPrivateStorage, get_storage

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbDep = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[LocalPrivateStorage, Depends(get_storage)]


def get_current_user(request: Request, db: DbDep, settings: SettingsDep) -> User:
    token = request.cookies.get(settings.access_cookie_name)
    if not token:
        raise AuthenticationError("Not signed in.")
    try:
        claims = decode_access_token(token, settings.jwt_secret_key.get_secret_value(), settings.jwt_issuer)
    except InvalidTokenError as exc:
        raise AuthenticationError("Session expired. Please sign in again.", code="token_invalid") from exc
    user = db.get(User, claims.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Session expired. Please sign in again.", code="account_inactive")
    # Tokens issued before a password change are no longer valid.
    if user.password_changed_at and claims.issued_at < user.password_changed_at:
        raise AuthenticationError("Session expired. Please sign in again.", code="token_revoked")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != UserRole.ADMIN.value:
        raise PermissionDeniedError("Administrator access required.")
    return user


def require_company_user(user: CurrentUser, settings: SettingsDep) -> User:
    if user.role != UserRole.COMPANY_USER.value or user.company_id is None:
        raise PermissionDeniedError("Company account required.")
    if settings.require_email_verification and user.email_verified_at is None:
        raise PermissionDeniedError("Confirm your e-mail address with the code we sent first.", code="email_not_verified")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
CompanyUser = Annotated[User, Depends(require_company_user)]


def get_own_company(user: CompanyUser, db: DbDep) -> Company:
    company = db.get(Company, user.company_id)
    if company is None:
        raise PermissionDeniedError("Company account required.")
    return company


OwnCompany = Annotated[Company, Depends(get_own_company)]


def get_verified_company(company: OwnCompany, settings: SettingsDep) -> Company:
    """The company, if an administrator has verified its trade licence and TIN (when required)."""
    from app.services.verification_service import ensure_verified

    ensure_verified(company, settings)
    return company


VerifiedCompany = Annotated[Company, Depends(get_verified_company)]


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
