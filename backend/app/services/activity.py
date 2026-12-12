"""Activity log helpers (company and admin timelines)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Activity


def log_company(db: Session, company_id: int, actor_user_id: int | None, kind: str, message: str) -> None:
    db.add(Activity(scope="company", company_id=company_id, actor_user_id=actor_user_id, kind=kind, message=message[:500]))


def log_admin(db: Session, actor_user_id: int | None, kind: str, message: str) -> None:
    db.add(Activity(scope="admin", company_id=None, actor_user_id=actor_user_id, kind=kind, message=message[:500]))


def recent(db: Session, scope: str, company_id: int | None = None, limit: int = 8) -> list[Activity]:
    stmt = select(Activity).where(Activity.scope == scope)
    if company_id is not None:
        stmt = stmt.where(Activity.company_id == company_id)
    return list(db.scalars(stmt.order_by(Activity.created_at.desc(), Activity.id.desc()).limit(limit)))


def short(text: str, n: int = 70) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"
