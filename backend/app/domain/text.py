"""Text normalisation shared by import, search and the ML model."""

from __future__ import annotations

import re

_NON_ALNUM = re.compile(r"[^a-z0-9\s]")
_SPACES = re.compile(r"\s+")


def clean_title(text: str | None) -> str:
    """Normalise a tender title exactly like the training notebook (STEP 6).

    lowercase → replace every character except a-z, 0-9 and whitespace with a space →
    collapse whitespace → strip. The released pipeline was trained on titles cleaned
    this way, so prediction input must be cleaned identically.
    """
    if text is None:
        return ""
    value = str(text).lower()
    value = _NON_ALNUM.sub(" ", value)
    value = _SPACES.sub(" ", value)
    return value.strip()


def collapse_spaces(text: str | None) -> str:
    """Trim and collapse internal whitespace (used for display fields)."""
    return _SPACES.sub(" ", str(text or "")).strip()


def normalize_procurement_method(raw: str | None) -> str:
    """'NCT, OTM' and 'NCT OTM' are the same method; return 'NCT, OTM'."""
    tokens = [t for t in re.split(r"[\s,]+", str(raw or "")) if t]
    return ", ".join(tokens)


def split_portal_category(category: str | None) -> tuple[str, str]:
    """'Software - Goods' → ('Software', 'Goods'). Unknown formats keep the whole value as domain."""
    value = collapse_spaces(category)
    if " - " in value:
        domain, _, tender_type = value.partition(" - ")
        return domain.strip(), tender_type.strip()
    return value, ""
