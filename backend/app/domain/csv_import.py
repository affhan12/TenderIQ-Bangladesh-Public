"""Validation and grouping of e-GP tender CSV files (pure Python).

The CSV format is the one produced by the data-collection notebook
(``tender_list_bangladesh.csv``)::

    serial_no, tender_id, tender_title, organization, category,
    procurement_method, publication_date, closing_date, source_url

The same tender ID can appear in several rows because one tender was returned
by the keyword searches of several domains (and occasionally with a different title). Rows are
never discarded silently: valid rows are grouped per tender ID and every row is kept
as a provenance record; invalid rows are reported with a reason.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from .constants import DOMAINS
from .dates import parse_egp_datetime
from .text import collapse_spaces, normalize_procurement_method, split_portal_category

REQUIRED_COLUMNS: tuple[str, ...] = (
    "tender_id",
    "tender_title",
    "organization",
    "category",
    "procurement_method",
    "publication_date",
    "closing_date",
)
OPTIONAL_COLUMNS: tuple[str, ...] = ("serial_no", "source_url")
TENDER_ID_RE = re.compile(r"^\d{3,9}$")
MAX_REPORTED_ERRORS = 200


@dataclass(slots=True)
class SourceRow:
    """One valid CSV row, kept verbatim for provenance."""

    row_number: int
    title: str
    organization: str
    portal_domain: str
    tender_type: str
    procurement_method: str
    published_at: datetime
    closing_at: datetime
    source_url: str
    raw: dict[str, str]

    @property
    def raw_json(self) -> str:
        return json.dumps(self.raw, ensure_ascii=False, sort_keys=True)

    @property
    def row_hash(self) -> str:
        return hashlib.sha256(self.raw_json.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class TenderGroup:
    """All valid rows sharing one e-GP tender ID."""

    egp_tender_id: str
    rows: list[SourceRow] = field(default_factory=list)

    @property
    def canonical(self) -> SourceRow:
        """The first row in file order is the canonical record; others stay as provenance."""
        return self.rows[0]

    @property
    def portal_domains(self) -> list[str]:
        seen: list[str] = []
        for r in self.rows:
            if r.portal_domain not in seen:
                seen.append(r.portal_domain)
        return seen

    @property
    def distinct_titles(self) -> list[str]:
        seen: list[str] = []
        for r in self.rows:
            if r.title not in seen:
                seen.append(r.title)
        return seen

    @property
    def has_title_conflict(self) -> bool:
        return len(self.distinct_titles) > 1


@dataclass(slots=True)
class InvalidRow:
    row_number: int
    reason: str


@dataclass(slots=True)
class ParsedCsv:
    file_name: str
    sha256: str
    missing_columns: list[str]
    total_rows: int
    groups: dict[str, TenderGroup]
    invalid_rows: list[InvalidRow]

    @property
    def valid_rows(self) -> int:
        return sum(len(g.rows) for g in self.groups.values())

    @property
    def unique_tender_ids(self) -> int:
        return len(self.groups)

    @property
    def duplicate_rows(self) -> int:
        """Valid rows that repeat a tender ID already seen in this file."""
        return self.valid_rows - self.unique_tender_ids

    @property
    def title_conflicts(self) -> int:
        return sum(1 for g in self.groups.values() if g.has_title_conflict)

    @property
    def can_import(self) -> bool:
        return not self.missing_columns and self.valid_rows > 0


def _validate_row(row_number: int, row: dict[str, str]) -> SourceRow | InvalidRow:
    tender_id = (row.get("tender_id") or "").strip()
    if not TENDER_ID_RE.match(tender_id):
        return InvalidRow(row_number, "tender_id must be a 3–9 digit number")
    title = collapse_spaces(row.get("tender_title"))
    if not title or title == "Â":
        return InvalidRow(row_number, "tender_title is empty")
    organization = collapse_spaces(row.get("organization"))
    if not organization:
        return InvalidRow(row_number, "organization is empty")
    domain, tender_type = split_portal_category(row.get("category"))
    if domain not in DOMAINS:
        return InvalidRow(row_number, f"category '{collapse_spaces(row.get('category'))}' is not one of the 10 domains")
    published = parse_egp_datetime(row.get("publication_date"))
    if published is None:
        return InvalidRow(row_number, "publication_date is not 'DD-Mon-YYYY HH:MM'")
    closing = parse_egp_datetime(row.get("closing_date"))
    if closing is None:
        return InvalidRow(row_number, "closing_date is not 'DD-Mon-YYYY HH:MM'")
    if closing < published:
        return InvalidRow(row_number, "closing_date is before publication_date")
    return SourceRow(
        row_number=row_number,
        title=title,
        organization=organization,
        portal_domain=domain,
        tender_type=tender_type,
        procurement_method=normalize_procurement_method(row.get("procurement_method")),
        published_at=published,
        closing_at=closing,
        source_url=(row.get("source_url") or "").strip(),
        raw={k: (v if v is not None else "") for k, v in row.items() if k is not None},
    )


def parse_tender_csv(content: bytes, file_name: str) -> ParsedCsv:
    """Parse and validate CSV bytes. Never raises for content problems; reports them instead."""
    sha256 = hashlib.sha256(content).hexdigest()
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    header = [h.strip() for h in (reader.fieldnames or [])]
    reader.fieldnames = header
    missing = [c for c in REQUIRED_COLUMNS if c not in header]

    groups: dict[str, TenderGroup] = {}
    invalid: list[InvalidRow] = []
    total = 0
    if not missing:
        for index, row in enumerate(reader, start=2):  # header is line 1
            if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
                continue
            total += 1
            result = _validate_row(index, row)
            if isinstance(result, InvalidRow):
                invalid.append(result)
                continue
            tender_id = row["tender_id"].strip()
            groups.setdefault(tender_id, TenderGroup(tender_id)).rows.append(result)
    else:
        total = sum(1 for _ in reader)
    return ParsedCsv(file_name=file_name, sha256=sha256, missing_columns=missing, total_rows=total, groups=groups, invalid_rows=invalid)
