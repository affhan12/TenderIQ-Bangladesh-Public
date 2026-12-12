"""SQLAlchemy engine and session factory."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(url: object | None = None, echo: bool | None = None) -> Engine:
    settings = get_settings()
    target = url or settings.sqlalchemy_url
    kwargs: dict[str, object] = {"echo": settings.db_echo if echo is None else echo, "pool_pre_ping": True, "future": True}
    is_sqlite = str(target).startswith("sqlite")
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update(pool_recycle=280, pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow)
    engine = create_engine(target, **kwargs)  # type: ignore[arg-type]
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _record):  # pragma: no cover - sqlite only
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

    return engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
