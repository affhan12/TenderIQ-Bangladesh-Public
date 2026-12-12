"""Runs of the daily e-GP scraper (one row per run)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.constants import ScrapeRunStatus

from .base import Base, BigId, enum_check


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"
    __table_args__ = (enum_check("status", ScrapeRunStatus), Index("ix_scrape_runs_status_started_at", "status", "started_at"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=ScrapeRunStatus.RUNNING.value)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    page_size: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Tenders published before this time were already covered by an earlier run.
    cutoff_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    pages_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_seen: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_tenders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_tenders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged_tenders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rule_labelled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unclassified: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_labels: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    newest_published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    snapshot_file: Mapped[str | None] = mapped_column(String(255), nullable=True)
    import_batch_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
