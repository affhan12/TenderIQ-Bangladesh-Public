"""Sending e-mail: SMTP when SMTP_HOST is set (e.g. Gmail with an app password), otherwise an .eml
file in <storage_dir>/outbox so nothing leaves the machine during development and tests."""

from __future__ import annotations

import re
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from app.core.config import Settings


class MailError(Exception):
    """The e-mail could not be sent (SMTP refused, network down, wrong app password ...)."""


def outbox_dir(settings: Settings) -> Path:
    folder = Path(settings.storage_dir) / "outbox"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def build(settings: Settings, to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


def send(settings: Settings, msg: EmailMessage, file_hint: str = "mail") -> None:
    if settings.smtp_host:
        try:
            client = smtplib.SMTP_SSL if settings.smtp_ssl else smtplib.SMTP
            with client(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
                if settings.smtp_starttls and not settings.smtp_ssl:
                    smtp.starttls()
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
                smtp.send_message(msg)
        except (smtplib.SMTPException, OSError) as exc:
            raise MailError(f"{type(exc).__name__}: {exc}") from exc
        return
    slug = re.sub(r"[^a-z0-9]+", "-", file_hint.lower()).strip("-")[:40] or "mail"
    (outbox_dir(settings) / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{slug}.eml").write_bytes(bytes(msg))
