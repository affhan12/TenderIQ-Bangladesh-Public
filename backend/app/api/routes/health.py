from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbDep
from app.services.classification_service import get_classifier

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness: the process is running. Does not touch the database."""
    return {"status": "ok", "service": "tenderiq-backend"}


@router.get("/health/ready")
def ready(db: DbDep) -> dict[str, object]:
    """Readiness: database reachable; reports whether the domain model is loaded."""
    db.execute(text("SELECT 1"))
    _, status = get_classifier()
    return {"status": "ok", "database": "ok", "domainModel": "loaded" if status.loaded else "unavailable"}
