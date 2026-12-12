from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from app.api.cookies import clear_session_cookies, set_session_cookies
from app.api.deps import CurrentUser, DbDep, SettingsDep, client_ip
from app.core.errors import AuthenticationError
from app.models import User
from app.schemas.auth import ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, RegisterRequest, ResetPasswordRequest, UserOut, VerifyEmailRequest
from app.schemas.common import Message
from app.services import auth_service, otp_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id, email=user.email, role=user.role, company_id=user.company_id, is_active=user.is_active, created_at=user.created_at, email_verified=user.email_verified_at is not None
    )


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, request: Request, response: Response, db: DbDep, settings: SettingsDep) -> UserOut:
    session = auth_service.login(db, body.email, body.password, settings, ip=client_ip(request), user_agent=request.headers.get("user-agent"))
    set_session_cookies(response, session, settings)
    return user_out(session.user)


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterRequest, request: Request, response: Response, db: DbDep, settings: SettingsDep) -> UserOut:
    """Self-registration creates a company user and its company. Administrators are created with the CLI only."""
    session = auth_service.register_company(db, body, settings, user_agent=request.headers.get("user-agent"))
    set_session_cookies(response, session, settings)
    if settings.require_email_verification:
        # The account exists even if the e-mail fails; the verify page can send the code again.
        otp_service.send_code(db, session.user, otp_service.VERIFY, settings, raise_on_mail_error=False)
    else:
        auth_service.mark_verified(db, session.user)
    return user_out(session.user)


@router.post("/refresh", response_model=UserOut)
def refresh(request: Request, response: Response, db: DbDep, settings: SettingsDep) -> UserOut | JSONResponse:
    """Rotate the refresh token (single use) and issue a new access token."""
    try:
        session = auth_service.rotate_refresh(db, request.cookies.get(settings.refresh_cookie_name), settings, user_agent=request.headers.get("user-agent"))
    except AuthenticationError as exc:
        failed = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code})
        clear_session_cookies(failed, settings)
        return failed
    set_session_cookies(response, session, settings)
    return user_out(session.user)


@router.post("/logout", response_model=Message)
def logout(request: Request, response: Response, db: DbDep, settings: SettingsDep) -> Message:
    auth_service.logout(db, request.cookies.get(settings.refresh_cookie_name))
    clear_session_cookies(response, settings)
    return Message(detail="Signed out.")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)


@router.post("/change-password", response_model=Message)
def change_password(body: ChangePasswordRequest, user: CurrentUser, request: Request, response: Response, db: DbDep, settings: SettingsDep) -> Message:
    session = auth_service.change_password(db, user, body.current_password, body.new_password, settings, user_agent=request.headers.get("user-agent"))
    set_session_cookies(response, session, settings)
    return Message(detail="Password changed. Other sessions have been signed out.")


@router.post("/verify-email", response_model=UserOut)
def verify_email(body: VerifyEmailRequest, user: CurrentUser, db: DbDep, settings: SettingsDep) -> UserOut:
    """Confirm the account's e-mail address with the 6-digit code."""
    return user_out(otp_service.verify_email(db, user, body.code, settings))


@router.post("/resend-verification", response_model=Message)
def resend_verification(user: CurrentUser, db: DbDep, settings: SettingsDep) -> Message:
    otp_service.resend_verification(db, user, settings)
    return Message(detail=f"A new code was sent to {user.email}.")


@router.post("/forgot-password", response_model=Message)
def forgot_password(body: ForgotPasswordRequest, db: DbDep, settings: SettingsDep) -> Message:
    """Always answers the same, so it cannot be used to find out which e-mail addresses have accounts."""
    otp_service.forgot_password(db, body.email, settings)
    return Message(detail="If an account uses this e-mail address, a reset code has been sent to it.")


@router.post("/reset-password", response_model=Message)
def reset_password(body: ResetPasswordRequest, db: DbDep, settings: SettingsDep) -> Message:
    otp_service.reset_password(db, body.email, body.code, body.new_password, settings)
    return Message(detail="Password changed. Sign in with your new password.")

