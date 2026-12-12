"""One-time e-mail codes for account verification and password reset.

* 6 digits, valid ``otp_minutes`` (10), at most ``otp_max_attempts`` (5) tries.
* Only an HMAC of the code (keyed with the JWT secret) is stored.
* A new code cancels the previous one; codes cannot be re-sent faster than ``otp_resend_seconds``.
* Password reset never reveals whether an e-mail address has an account.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import mailer
from app.core.config import Settings
from app.core.errors import TooManyRequestsError, ValidationAppError
from app.core.passwords import hash_password
from app.domain.dates import utcnow
from app.models import EmailOtp, User

from .auth_service import normalize_email, revoke_all

logger = logging.getLogger(__name__)

VERIFY = "verify_email"
RESET = "reset_password"


def _hash(code: str, settings: Settings) -> str:
    return hmac.new(settings.jwt_secret_key.get_secret_value().encode(), code.encode(), hashlib.sha256).hexdigest()


def _latest(db: Session, user: User, purpose: str) -> EmailOtp | None:
    return db.scalar(select(EmailOtp).where(EmailOtp.user_id == user.id, EmailOtp.purpose == purpose).order_by(EmailOtp.id.desc()))


def _message(settings: Settings, purpose: str, code: str) -> tuple[str, str]:
    minutes = settings.otp_minutes
    if purpose == VERIFY:
        return (
            f"TenderIQ verification code: {code}",
            f"Welcome to TenderIQ Bangladesh.\n\nYour verification code is: {code}\n\nIt is valid for {minutes} minutes. "
            "If you did not create an account, you can ignore this e-mail.",
        )
    return (
        f"TenderIQ password reset code: {code}",
        f"Your TenderIQ password reset code is: {code}\n\nIt is valid for {minutes} minutes. "
        "If you did not ask to reset your password, ignore this e-mail; your password stays the same.",
    )


def send_code(db: Session, user: User, purpose: str, settings: Settings, *, raise_on_mail_error: bool = True) -> None:
    now = utcnow()
    last = _latest(db, user, purpose)
    if last and last.used_at is None and (now - last.created_at).total_seconds() < settings.otp_resend_seconds:
        raise TooManyRequestsError(f"Please wait {settings.otp_resend_seconds} seconds before asking for another code.")
    db.execute(update(EmailOtp).where(EmailOtp.user_id == user.id, EmailOtp.purpose == purpose, EmailOtp.used_at.is_(None)).values(used_at=now))
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(EmailOtp(user_id=user.id, purpose=purpose, code_hash=_hash(code, settings), expires_at=now + timedelta(minutes=settings.otp_minutes), created_at=now))
    db.commit()
    subject, body = _message(settings, purpose, code)
    try:
        mailer.send(settings, mailer.build(settings, user.email, subject, body), f"{purpose}-user{user.id}")
    except mailer.MailError as exc:
        logger.warning("e-mail code not sent", extra={"user_id": user.id, "purpose": purpose, "error": str(exc)})
        if raise_on_mail_error:
            raise ValidationAppError("The e-mail could not be sent. Check the e-mail settings (SMTP) and try again.", code="mail_failed") from exc


def check_code(db: Session, user: User, purpose: str, code: str, settings: Settings) -> None:
    """Consume a valid code or raise. Wrong codes count towards the attempt limit."""
    otp = _latest(db, user, purpose)
    now = utcnow()
    if otp is None or otp.used_at is not None or otp.expires_at <= now:
        raise ValidationAppError("This code has expired. Ask for a new one.", code="otp_expired")
    if not hmac.compare_digest(otp.code_hash, _hash(code.strip(), settings)):
        otp.attempts += 1
        if otp.attempts >= settings.otp_max_attempts:
            otp.used_at = now
            db.commit()
            raise ValidationAppError("Too many wrong codes. Ask for a new one.", code="otp_locked")
        db.commit()
        raise ValidationAppError(f"Wrong code. {settings.otp_max_attempts - otp.attempts} attempt(s) left.", code="otp_wrong")
    otp.used_at = now


# --------------------------------------------------------------------------- flows


def verify_email(db: Session, user: User, code: str, settings: Settings) -> User:
    if user.email_verified_at is None:
        check_code(db, user, VERIFY, code, settings)
        user.email_verified_at = utcnow()
        db.commit()
    return user


def resend_verification(db: Session, user: User, settings: Settings) -> None:
    if user.email_verified_at is not None:
        raise ValidationAppError("Your e-mail address is already verified.", code="already_verified")
    send_code(db, user, VERIFY, settings)


def forgot_password(db: Session, email: str, settings: Settings) -> None:
    """Send a reset code if the address belongs to an active account. Says nothing either way."""
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or not user.is_active:
        return
    try:
        send_code(db, user, RESET, settings, raise_on_mail_error=False)
    except TooManyRequestsError:
        return  # a code was sent moments ago; answer the same as always


def reset_password(db: Session, email: str, code: str, new_password: str, settings: Settings) -> None:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or not user.is_active:
        raise ValidationAppError("This code has expired. Ask for a new one.", code="otp_expired")
    check_code(db, user, RESET, code, settings)
    user.password_hash = hash_password(new_password)
    user.password_changed_at = utcnow().replace(microsecond=0)
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()  # the code proves the address
    revoke_all(db, user.id)
    db.commit()
