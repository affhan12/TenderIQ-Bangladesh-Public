"""Daily e-GP scraper: tender portal status, keyword-rule domain labels and scraper runs.

Only adds: two nullable columns on ``tenders``, the value ``rule`` to the allowed
``tender_domains.source`` values, and the new table ``scrape_runs``. Existing rows are not changed.

Revision ID: 0002_egp_scraper
Revises: 0001_initial
Create Date: 2026-11-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_egp_scraper"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
SOURCE_CHECK = "ck_tender_domains_source_valid"
OLD_SOURCES = ("portal", "model", "admin")
NEW_SOURCES = ("portal", "model", "admin", "rule")
RUN_STATUS = ("running", "succeeded", "failed")


def _in(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _replace_source_check(values: tuple[str, ...]) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        # SQLite cannot alter constraints; batch mode rebuilds the table with the new check.
        existing = {c.get("name") for c in sa.inspect(bind).get_check_constraints("tender_domains")}
        with op.batch_alter_table("tender_domains", recreate="always") as batch:
            if SOURCE_CHECK in existing:
                batch.drop_constraint(SOURCE_CHECK, type_="check")
            batch.create_check_constraint(SOURCE_CHECK, _in("source", *values))
    else:
        op.drop_constraint(SOURCE_CHECK, "tender_domains", type_="check")
        op.create_check_constraint(SOURCE_CHECK, "tender_domains", _in("source", *values))


def upgrade() -> None:
    with op.batch_alter_table("tenders") as batch:
        batch.add_column(sa.Column("portal_status", sa.String(32), nullable=True))
        batch.add_column(sa.Column("portal_status_seen_at", sa.DateTime(), nullable=True))

    _replace_source_check(NEW_SOURCES)

    op.create_table(
        "scrape_runs",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("base_url", sa.String(255), nullable=False),
        sa.Column("page_size", sa.Integer(), nullable=False),
        sa.Column("cutoff_at", sa.DateTime(), nullable=False),
        sa.Column("pages_fetched", sa.Integer(), nullable=False),
        sa.Column("rows_seen", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("new_tenders", sa.Integer(), nullable=False),
        sa.Column("updated_tenders", sa.Integer(), nullable=False),
        sa.Column("unchanged_tenders", sa.Integer(), nullable=False),
        sa.Column("rule_labelled", sa.Integer(), nullable=False),
        sa.Column("unclassified", sa.Integer(), nullable=False),
        sa.Column("model_labels", sa.Integer(), nullable=False),
        sa.Column("newest_published_at", sa.DateTime(), nullable=True),
        sa.Column("stop_reason", sa.String(32), nullable=True),
        sa.Column("snapshot_file", sa.String(255), nullable=True),
        sa.Column("import_batch_id", BigId, nullable=True),
        sa.Column("error_message", sa.String(1000), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_scrape_runs"),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"], name="fk_scrape_runs_import_batch_id_import_batches", ondelete="SET NULL"),
        sa.CheckConstraint(_in("status", *RUN_STATUS), name="ck_scrape_runs_status_valid"),
    )
    op.create_index("ix_scrape_runs_status_started_at", "scrape_runs", ["status", "started_at"])


def downgrade() -> None:
    """Remove the scraper additions. Deletes scraper runs and keyword-rule labels — development databases only."""
    op.drop_index("ix_scrape_runs_status_started_at", table_name="scrape_runs")
    op.drop_table("scrape_runs")
    op.execute("DELETE FROM tender_domains WHERE source = 'rule'")
    _replace_source_check(OLD_SOURCES)
    with op.batch_alter_table("tenders") as batch:
        batch.drop_column("portal_status_seen_at")
        batch.drop_column("portal_status")
