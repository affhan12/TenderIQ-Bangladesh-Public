"""Rule-based proposal of eligibility requirements from tender document text.

This module only *proposes* requirements. Every proposal is stored with
``review_status = proposed`` and is ignored by matching until an administrator
approves or edits it. Patterns are deliberately conservative: a missed requirement
can be added by the reviewer, while a wrong value would mislead companies.

Input is a list of (page_number, page_text). Output carries the page and the
exact sentence the value came from, so reviewers can check it against the PDF.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from .amounts import find_amount
from .constants import RequirementType
from .matching import format_bdt

_WORD_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fifteen": 15,
}
_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(])|\n{2,}|\n(?=\s*(?:\d+\.|\([a-z0-9]+\)|[a-z]\)|•|-)\s)")
_YEARS_RE = re.compile(
    r"(?:minimum|at\s+least|not\s+less\s+than|min\.?)\s+(?:of\s+)?(?P<n>\d{1,2}|" + "|".join(_WORD_NUMBERS) + r")\s*(?:\(\s*\w+\s*\)\s*)?years?\b[^.]{0,80}?\bexperience",
    re.IGNORECASE,
)
_YEARS_RE_2 = re.compile(
    r"experience[^.]{0,60}?(?:minimum|at\s+least|not\s+less\s+than)\s+(?:of\s+)?(?P<n>\d{1,2}|" + "|".join(_WORD_NUMBERS) + r")\s*(?:\(\s*\w+\s*\)\s*)?years?\b",
    re.IGNORECASE,
)
_TURNOVER_RE = re.compile(r"\b(?:average\s+)?annual\s+(?:\w+\s+){0,2}turnover\b", re.IGNORECASE)
_LIQUID_RE = re.compile(r"\b(?:liquid\s+assets?|working\s+capital|line\s+of\s+credit|access\s+to\s+credit)\b", re.IGNORECASE)
_SIMILAR_RE = re.compile(r"\bsimilar\s+(?:nature|contracts?|works?|assignments?|projects?|services?|supplies)\b", re.IGNORECASE)
_TRADE_RE = re.compile(r"\btrade\s+licen[cs]e\b", re.IGNORECASE)
_TIN_RE = re.compile(r"\b(?:e-?TIN|TIN)\b(?:\s+certificate)?|\btax\s+(?:identification|clearance|return)\b|\bIT-?10B\b", re.IGNORECASE)
_VAT_RE = re.compile(r"\bVAT\s+registration\b|\bBIN\b(?:\s+certificate)?|\bbusiness\s+identification\s+number\b", re.IGNORECASE)
_ISO_RE = re.compile(r"\bISO(?:/IEC)?\s*[-:]?\s*(?P<std>\d{4,5})(?::\d{4})?\b", re.IGNORECASE)
_OPTIONAL_HINT = re.compile(r"\b(?:preferable|preferred|desirable|advantage|optional)\b", re.IGNORECASE)
MAX_SNIPPET = 320


@dataclass(slots=True, frozen=True)
class ProposedRequirement:
    req_type: RequirementType
    label: str
    value_num: Decimal | None
    source_page: int
    source_text: str
    mandatory: bool


def _sentences(text: str) -> list[str]:
    cleaned = text.replace("\r", "")
    parts = _SENTENCE_SPLIT.split(cleaned)
    return [re.sub(r"\s+", " ", p).strip() for p in parts if p and p.strip()]


def _snippet(sentence: str) -> str:
    return sentence if len(sentence) <= MAX_SNIPPET else sentence[: MAX_SNIPPET - 1].rstrip() + "…"


def _years(sentence: str) -> int | None:
    for regex in (_YEARS_RE, _YEARS_RE_2):
        m = regex.search(sentence)
        if m:
            raw = m.group("n").lower()
            value = int(raw) if raw.isdigit() else _WORD_NUMBERS.get(raw)
            if value and 0 < value <= 50:
                return value
    return None


def _propose_from_sentence(sentence: str, page: int) -> list[ProposedRequirement]:
    out: list[ProposedRequirement] = []
    mandatory = not bool(_OPTIONAL_HINT.search(sentence))
    snippet = _snippet(sentence)

    years = _years(sentence)
    if years is not None and not _SIMILAR_RE.search(sentence):
        out.append(ProposedRequirement(RequirementType.EXPERIENCE_YEARS, f"At least {years} years of general experience", Decimal(years), page, snippet, mandatory))

    amount = find_amount(sentence)
    if amount is not None:
        if _TURNOVER_RE.search(sentence):
            out.append(ProposedRequirement(RequirementType.TURNOVER, f"Average annual turnover of {format_bdt(amount)} or more", amount, page, snippet, mandatory))
        elif _LIQUID_RE.search(sentence):
            out.append(ProposedRequirement(RequirementType.LIQUID_ASSETS, f"Liquid assets of {format_bdt(amount)} or more", amount, page, snippet, mandatory))
        elif _SIMILAR_RE.search(sentence):
            out.append(ProposedRequirement(RequirementType.SIMILAR_CONTRACT, f"At least one similar contract of {format_bdt(amount)} or more", amount, page, snippet, mandatory))

    if _TRADE_RE.search(sentence):
        out.append(ProposedRequirement(RequirementType.TRADE_LICENCE, "Valid trade licence", None, page, snippet, mandatory))
    if _TIN_RE.search(sentence):
        out.append(ProposedRequirement(RequirementType.TAX_CERTIFICATE, "Valid TIN / tax certificate", None, page, snippet, mandatory))
    if _VAT_RE.search(sentence):
        out.append(ProposedRequirement(RequirementType.VAT_REGISTRATION, "VAT registration (BIN) certificate", None, page, snippet, mandatory))
    iso = _ISO_RE.search(sentence)
    if iso:
        out.append(ProposedRequirement(RequirementType.CERTIFICATION, f"ISO {iso.group('std')} certification", None, page, snippet, mandatory))
    return out


def propose_requirements(pages: list[tuple[int, str]]) -> list[ProposedRequirement]:
    """Return de-duplicated requirement proposals, in document order.

    Duplicates (same type and same value/label) keep the first occurrence so the
    reviewer sees the earliest page where the condition appears.
    """
    seen: set[tuple[str, str]] = set()
    proposals: list[ProposedRequirement] = []
    for page_no, text in pages:
        if not text or not text.strip():
            continue
        for sentence in _sentences(text):
            for prop in _propose_from_sentence(sentence, page_no):
                key = (prop.req_type.value, str(prop.value_num) if prop.value_num is not None else prop.label.lower())
                if key in seen:
                    continue
                seen.add(key)
                proposals.append(prop)
    return proposals
