"""Registration, login, refresh-token rotation, logout and password changes."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthenticationError, ConflictError, PermissionDeniedError, TooManyRequestsError, ValidationAppError
from app.core.passwords import hash_password, needs_rehash, verify_password
from app.core.tokens import create_access_token, hash_token, new_csrf_token, new_refresh_token
from app.domain.constants import UserRole
from app.domain.dates import utcnow
from app.models import Company, LoginAttempt, RefreshToken, User
from app.schemas.auth import RegisterRequest

from .activity import log_admin

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class IssuedSession:
    user: User
    access_token: str
    access_expires: datetime
    refresh_token: str
    refresh_expires: datetime
    csrf_token: str


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _issue(db: Session, user: User, settings: Settings, family_id: str | None = None, user_agent: str | None = None) -> IssuedSession:
    access, access_exp = create_access_token(user.id, user.role, settings.jwt_secret_key.get_secret_value(), timedelta(minutes=settings.access_token_minutes), settings.jwt_issuer)
    refresh = new_refresh_token()
    refresh_exp = utcnow() + timedelta(days=settings.refresh_token_days)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            family_id=family_id or uuid.uuid4().hex,
            expires_at=refresh_exp,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    return IssuedSession(user, access, access_exp.replace(tzinfo=None), refresh, refresh_exp, new_csrf_token())


def register_company(db: Session, req: RegisterRequest, settings: Settings, user_agent: str | None = None) -> IssuedSession:
    email = normalize_email(req.email)
    if db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError("An account with this email already exists.", code="email_taken")
    company = Company(legal_name=req.legal_name, company_type=req.company_type, district=req.district, profile_status="incomplete")
    db.add(company)
    db.flush()
    user = User(email=email, password_hash=hash_password(req.password), role=UserRole.COMPANY_USER.value, company_id=company.id, is_active=True)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # concurrent registration with the same email
        db.rollback()
        raise ConflictError("An account with this email already exists.", code="email_taken") from exc
    session = _issue(db, user, settings, user_agent=user_agent)
    user.last_login_at = utcnow()
    db.commit()
    logger.info("company registered", extra={"user_id": user.id, "company_id": company.id})
    return session


def _check_throttle(db: Session, email: str, settings: Settings) -> None:
    since = utcnow() - timedelta(minutes=settings.login_window_minutes)
    failures = db.scalar(select(func.count(LoginAttempt.id)).where(LoginAttempt.email == email, LoginAttempt.created_at >= since)) or 0
    if failures >= settings.login_max_attempts:
        raise TooManyRequestsError("Too many failed sign-in attempts. Try again in a few minutes.")


def login(db: Session, email: str, password: str, settings: Settings, ip: str | None = None, user_agent: str | None = None) -> IssuedSession:
    email = normalize_email(email)
    _check_throttle(db, email, settings)
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None) or user is None:
        db.add(LoginAttempt(email=email, ip_address=ip))
        db.commit()
        raise AuthenticationError("Incorrect email or password.", code="invalid_credentials")
    if not user.is_active:
        raise PermissionDeniedError("This account has been deactivated. Contact the TenderIQ administrator.", code="account_inactive")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
    user.last_login_at = utcnow()
    session = _issue(db, user, settings, user_agent=user_agent)
    db.commit()
    return session


def rotate_refresh(db: Session, refresh_token: str | None, settings: Settings, user_agent: str | None = None) -> IssuedSession:
    """Exchange a refresh token for a new pair. Reuse of a revoked token revokes the whole family."""
    if not refresh_token:
        raise AuthenticationError("Not signed in.")
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    now = utcnow()
    if row is None:
        raise AuthenticationError("Session expired. Please sign in again.", code="refresh_invalid")
    if row.revoked_at is not None:
        db.execute(update(RefreshToken).where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
        db.commit()
        logger.warning("refresh token reuse detected; family revoked", extra={"user_id": row.user_id})
        raise AuthenticationError("Session expired. Please sign in again.", code="refresh_reused")
    if row.expires_at <= now:
        raise AuthenticationError("Session expired. Please sign in again.", code="refresh_expired")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Session expired. Please sign in again.", code="account_inactive")
    session = _issue(db, user, settings, family_id=row.family_id, user_agent=user_agent)
    db.flush()
    new_row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(session.refresh_token)))
    row.revoked_at = now
    row.replaced_by_id = new_row.id if new_row else None
    db.commit()
    return session


def logout(db: Session, refresh_token: str | None) -> None:
    if not refresh_token:
        return
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if row:
        db.execute(update(RefreshToken).where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
        db.commit()


def revoke_all(db: Session, user_id: int) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def change_password(db: Session, user: User, current: str, new: str, settings: Settings, user_agent: str | None = None) -> IssuedSession:
    if not verify_password(current, user.password_hash):
        raise ValidationAppError("Current password is incorrect.", code="wrong_password")
    if verify_password(new, user.password_hash):
        raise ValidationAppError("Choose a password different from the current one.", code="same_password")
    user.password_hash = hash_password(new)
    # Whole seconds: MySQL DATETIME rounds fractions, and access-token `iat` is in whole seconds.
    user.password_changed_at = utcnow().replace(microsecond=0)
    revoke_all(db, user.id)  # sign out other sessions
    session = _issue(db, user, settings, user_agent=user_agent)
    db.commit()
    return session


def create_admin(db: Session, email: str, password: str) -> User:
    """CLI-only. There is deliberately no HTTP endpoint that creates administrators."""
    email = normalize_email(email)
    if db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError(f"A user with email {email} already exists.")
    user = User(email=email, password_hash=hash_password(password), role=UserRole.ADMIN.value, company_id=None, is_active=True, email_verified_at=utcnow())
    db.add(user)
    db.flush()
    log_admin(db, user.id, "admin_created", f"Administrator account created: {email}")
    db.commit()
    return user


def mark_verified(db: Session, user: User) -> None:
    """Used when e-mail verification is switched off (REQUIRE_EMAIL_VERIFICATION=false)."""
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
        db.commit()

