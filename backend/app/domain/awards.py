"""Contract awards from the public e-GP eContracts (Awarded Contracts) list — parsing rules (pure Python).

The award CSV is produced by ``research/notebooks/TenderIQ_eGP_Award_Intelligence.ipynb`` (file
``egp_awards_clean_5000.csv``). Required columns: ``tender_id``, ``title``, ``awarded_to``. Optional:
``ministry``, ``procuring_entity``, ``method``, ``district``, ``signing_date``, ``value_bdt``, ``domain``.
``domain`` holds the released model's labels joined with "; " ("Other" when none applied).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from .constants import DOMAINS

OTHER_DOMAIN = "Other"
REQUIRED_COLUMNS = ("tender_id", "title", "awarded_to")
_TENDER_ID = re.compile(r"^\d{3,9}$")
_MS_PREFIX = re.compile(r"\b(?:m\s*/\s*s|messrs|mess)\b\.?", re.IGNORECASE)
_NON_ALNUM = re.compile(r"[^a-z0-9() ]")
_SPACES = re.compile(r"\s+")
_DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y")


def normalize_company(name: str | None) -> str:
    """Grouping key for a winner name: "M/S. Smart Technologies (BD) Ltd." == "SMART TECHNOLOGIES (BD) LIMITED"."""
    value = _MS_PREFIX.sub(" ", str(name or "")).lower()
    value = value.replace("&", " and ")
    value = re.sub(r"\blimited\b", "ltd", value)
    value = re.sub(r"\bprivate\b", "pvt", value)
    value = _NON_ALNUM.sub(" ", value)
    return _SPACES.sub(" ", value).strip()


def parse_date(value: str | None) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str | None) -> float | None:
    text = str(value or "").replace(",", "").strip()
    if not text:
        return None
    try:
        amount = float(text)
    except ValueError:
        return None
    return amount if amount >= 0 else None


def parse_domains(value: str | None) -> tuple[str, ...]:
    """Known domains in the given order; "Other" when none is known."""
    found = []
    for part in str(value or "").split(";"):
        name = part.strip()
        if name in DOMAINS and name not in found:
            found.append(name)
    return tuple(found) or (OTHER_DOMAIN,)


@dataclass(frozen=True, slots=True)
class AwardRow:
    egp_tender_id: str
    title: str
    awarded_to: str
    winner_key: str
    ministry: str
    procuring_entity: str
    procurement_method: str
    district: str
    signing_date: date | None
    value_bdt: float | None
    domains: tuple[str, ...]

    @property
    def row_hash(self) -> str:
        """Identity of an award record: the same tender, winner, value and date is one award."""
        key = "|".join([self.egp_tender_id, self.winner_key, f"{self.value_bdt or 0:.2f}", str(self.signing_date or "")])
        return hashlib.sha256(key.encode("utf-8")).hexdigest()


@dataclass
class AwardParseResult:
    rows: list[AwardRow] = field(default_factory=list)
    invalid: list[tuple[int, str]] = field(default_factory=list)
    duplicates_in_file: int = 0


def _cut(value: str | None, limit: int) -> str:
    return _SPACES.sub(" ", str(value or "")).strip()[:limit]


def parse_award_csv(content: bytes) -> AwardParseResult:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    columns = set(reader.fieldnames or [])
    missing = [c for c in REQUIRED_COLUMNS if c not in columns]
    if missing:
        raise ValueError(f"Award CSV is missing required columns: {', '.join(missing)}")

    result = AwardParseResult()
    seen: set[str] = set()
    for line, raw in enumerate(reader, start=2):
        tender_id = str(raw.get("tender_id") or "").strip()
        if tender_id.endswith(".0"):  # written by pandas as a float
            tender_id = tender_id[:-2]
        title = _cut(raw.get("title"), 1000)
        awarded_to = _cut(raw.get("awarded_to"), 500)
        if not _TENDER_ID.match(tender_id):
            result.invalid.append((line, "tender_id must be 3-9 digits"))
            continue
        if not title or not awarded_to:
            result.invalid.append((line, "title and awarded_to are required"))
            continue
        row = AwardRow(
            egp_tender_id=tender_id,
            title=title,
            awarded_to=awarded_to,
            winner_key=normalize_company(awarded_to)[:255] or awarded_to.lower()[:255],
            ministry=_cut(raw.get("ministry"), 500),
            procuring_entity=_cut(raw.get("procuring_entity"), 500),
            procurement_method=_cut(raw.get("method"), 32),
            district=_cut(raw.get("district"), 64),
            signing_date=parse_date(raw.get("signing_date")),
            value_bdt=parse_amount(raw.get("value_bdt")),
            domains=parse_domains(raw.get("domain")),
        )
        if row.row_hash in seen:
            result.duplicates_in_file += 1
            continue
        seen.add(row.row_hash)
        result.rows.append(row)
    return result


def quartiles(values: list[float]) -> tuple[float, float, float] | None:
    """25th percentile, median and 75th percentile (linear interpolation, like pandas)."""
    data = sorted(v for v in values if v is not None)
    if not data:
        return None

    def q(p: float) -> float:
        pos = (len(data) - 1) * p
        low = int(pos)
        high = min(low + 1, len(data) - 1)
        return data[low] + (data[high] - data[low]) * (pos - low)

    return q(0.25), q(0.5), q(0.75)
