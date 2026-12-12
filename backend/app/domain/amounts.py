"""Parse money amounts written in Bangladeshi tender documents into BDT."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_MULTIPLIERS: dict[str, Decimal] = {
    "crore": Decimal(10_000_000),
    "crores": Decimal(10_000_000),
    "cr": Decimal(10_000_000),
    "lac": Decimal(100_000),
    "lacs": Decimal(100_000),
    "lakh": Decimal(100_000),
    "lakhs": Decimal(100_000),
    "lak": Decimal(100_000),
    "million": Decimal(1_000_000),
    "mn": Decimal(1_000_000),
    "billion": Decimal(1_000_000_000),
}

#: e.g. "Tk. 2.00 crore", "BDT 50,00,000", "Taka 5.5 million", "Tk.30.00 lac"
AMOUNT_RE = re.compile(
    r"(?:tk\.?|bdt|taka)\s*[:\-]?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>crores?|cr\b|lacs?|lakhs?|lak\b|million|mn\b|billion)?",
    re.IGNORECASE,
)
#: Amount written before the currency, e.g. "2.00 crore taka"
AMOUNT_UNIT_FIRST_RE = re.compile(
    r"(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>crores?|lacs?|lakhs?|million)\s*(?:tk\.?|bdt|taka)?",
    re.IGNORECASE,
)


def to_bdt(number: str, unit: str | None) -> Decimal | None:
    """Combine a numeric string and an optional unit word into a BDT amount."""
    try:
        value = Decimal(number.replace(",", ""))
    except InvalidOperation:
        return None
    if unit:
        multiplier = _MULTIPLIERS.get(unit.lower().rstrip("."))
        if multiplier is None:
            return None
        value *= multiplier
    return value


def find_amount(text: str) -> Decimal | None:
    """Return the first BDT amount found in ``text`` (or None)."""
    for regex in (AMOUNT_RE, AMOUNT_UNIT_FIRST_RE):
        match = regex.search(text)
        if match:
            amount = to_bdt(match.group("num"), match.group("unit"))
            if amount is not None and amount > 0:
                return amount
    return None
