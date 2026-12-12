"""Parser for the HTML rows returned by the e-GP tender search (pure Python, standard library).

The portal's search page loads results with ``POST /TenderDetailsServlet`` (``funName=AllTenders``),
which returns table rows like::

    <tr><td>1</td>
        <td>1367183,<br/>BKB/HO/ICT-OP/.../498,<br/><label>Live</label></td>
        <td>Goods,<br/><form ...><input type="hidden" name="id" value="1367183"/>
            <a ...><span><p>Expected Credit Loss (ECL) Software ...</p></span></a></form></td>
        <td>Bangladesh Krishi Bank ...</td>
        <td>NCT,<br/>OTM</td>
        <td>22-Nov-2026 23:46,<br/>03-Dec-2026 13:00</td></tr>

Rows that cannot be read completely are returned as ``SkippedRow`` with a reason; nothing is
dropped silently.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser

from app.domain.dates import parse_egp_datetime
from app.domain.text import collapse_spaces, normalize_procurement_method

_ID_RE = re.compile(r"\b(\d{3,9})\b")
_VOID = {"br", "input", "img", "hr", "meta", "link"}


@dataclass(slots=True)
class _Cell:
    segments: list[list[str]] = field(default_factory=lambda: [[]])
    paragraph: list[str] = field(default_factory=list)
    inputs: dict[str, str] = field(default_factory=dict)

    def texts(self) -> list[str]:
        out = [collapse_spaces(" ".join(s)).strip().strip(",").strip() for s in self.segments]
        return [t for t in out if t]


class _RowCollector(HTMLParser):
    """Collects the direct <td> cells of every top-level <tr>, splitting cell text at <br>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[_Cell]] = []
        self._row: list[_Cell] | None = None
        self._cell: _Cell | None = None
        self._nested = 0  # elements of a nested table inside a cell
        self._in_p = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr" and self._cell is None:
            if self._row is not None:  # previous row was not closed
                self.rows.append(self._row)
            self._row = []
            return
        if self._row is None:
            return
        if tag == "td" and self._cell is None:
            self._cell = _Cell()
            return
        if self._cell is None:
            return
        if tag in ("table", "tr", "td"):
            self._nested += 1
        if tag == "br":
            self._cell.segments.append([])
        elif tag == "p":
            self._in_p += 1
        elif tag == "input":
            a = dict(attrs)
            if a.get("name"):
                self._cell.inputs[a["name"] or ""] = a.get("value") or ""

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self._cell is not None and self._nested and tag in ("table", "tr", "td"):
            self._nested -= 1
            return
        if tag == "p" and self._in_p:
            self._in_p -= 1
        elif tag == "td" and self._cell is not None:
            assert self._row is not None
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None and self._cell is None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is None:
            return
        self._cell.segments[-1].append(data)
        if self._in_p:
            self._cell.paragraph.append(data)

    def close(self) -> None:
        super().close()
        if self._row is not None:  # unterminated last row
            if self._cell is not None:
                self._row.append(self._cell)
            self.rows.append(self._row)
            self._row = self._cell = None


@dataclass(slots=True)
class ListingRow:
    egp_tender_id: str
    reference_no: str
    portal_status: str
    tender_nature: str
    title: str
    organization: str
    procurement_method: str
    publication_raw: str
    closing_raw: str
    published_at: datetime
    closing_at: datetime

    def raw(self) -> dict[str, str]:
        """The values exactly as shown by the portal (stored as provenance)."""
        return {
            "egp_tender_id": self.egp_tender_id,
            "reference_no": self.reference_no,
            "portal_status": self.portal_status,
            "tender_nature": self.tender_nature,
            "tender_title": self.title,
            "organization": self.organization,
            "procurement_method": self.procurement_method,
            "publication_date": self.publication_raw,
            "closing_date": self.closing_raw,
        }

    @property
    def raw_json(self) -> str:
        return json.dumps(self.raw(), ensure_ascii=False, sort_keys=True)

    @property
    def row_hash(self) -> str:
        return hashlib.sha256(self.raw_json.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class SkippedRow:
    position: int
    reason: str
    text: str


@dataclass(slots=True)
class ParsedListing:
    rows: list[ListingRow]
    skipped: list[SkippedRow]

    @property
    def is_empty(self) -> bool:
        return not self.rows and not self.skipped


def parse_listing(html: str) -> ParsedListing:
    collector = _RowCollector()
    collector.feed(html)
    collector.close()
    rows: list[ListingRow] = []
    skipped: list[SkippedRow] = []
    position = 0
    for cells in collector.rows:
        if len(cells) < 6:
            continue  # header or layout rows
        position += 1
        preview = " | ".join(" ".join(c.texts()) for c in cells)[:300]
        id_parts = cells[1].texts()
        id_match = _ID_RE.search(id_parts[0]) if id_parts else None
        hidden_id = cells[2].inputs.get("id", "").strip()
        tender_id = id_match.group(1) if id_match else (hidden_id if _ID_RE.fullmatch(hidden_id or "") else "")
        if not tender_id:
            skipped.append(SkippedRow(position, "no tender ID", preview))
            continue
        title = collapse_spaces(" ".join(cells[2].paragraph))
        nature_parts = cells[2].texts()
        nature = nature_parts[0] if nature_parts else ""
        if not title:
            title = collapse_spaces(" ".join(nature_parts[1:]))
        if not title or title == "Â":
            skipped.append(SkippedRow(position, "empty title", preview))
            continue
        organization = collapse_spaces(", ".join(cells[3].texts()))  # same as the notebook: parts joined by ", "
        if not organization:
            skipped.append(SkippedRow(position, "empty organization", preview))
            continue
        dates = cells[5].texts()
        publication_raw = dates[0] if dates else ""
        closing_raw = dates[1] if len(dates) > 1 else ""
        published = parse_egp_datetime(publication_raw)
        closing = parse_egp_datetime(closing_raw)
        if published is None or closing is None:
            skipped.append(SkippedRow(position, "publication or closing date not readable", preview))
            continue
        rows.append(
            ListingRow(
                egp_tender_id=tender_id,
                reference_no=id_parts[1] if len(id_parts) > 2 else "",
                portal_status=id_parts[-1] if len(id_parts) > 1 else "",
                tender_nature=nature if nature != title else "",
                title=title,
                organization=organization,
                procurement_method=normalize_procurement_method(" ".join(cells[4].texts())),
                publication_raw=publication_raw,
                closing_raw=closing_raw,
                published_at=published,
                closing_at=closing,
            )
        )
    return ParsedListing(rows, skipped)
