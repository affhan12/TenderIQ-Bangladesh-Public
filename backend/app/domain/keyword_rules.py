"""Keyword-rule domain labels for newly scraped tenders (pure Python).

The original dataset was collected by searching the e-GP portal once per keyword: a tender got
the domain whose keyword search returned it (collection label, source ``portal``). The daily
scraper collects every new tender without a keyword, so it labels titles locally with the same
keyword lists (source ``rule``).

Local matching is not the portal's search engine. Measured on the 10,582 tenders of the original
dataset, rule labels equal the collection labels for 75.6% of tenders, share at least one domain
for 87.6%, and 10.0% of titles match no keyword. Rule labels are therefore stored separately and
never presented as collection labels.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .constants import DOMAINS
from .text import clean_title

KEYWORDS_PATH = Path(__file__).with_name("domain_keywords.json")


@dataclass(frozen=True, slots=True)
class RuleMatch:
    domain: str
    keywords: tuple[str, ...]


class KeywordRules:
    """Whole-word, case-insensitive keyword matching on titles cleaned like the model input."""

    def __init__(self, keywords: dict[str, list[str]], exclusions: dict[str, dict[str, list[str]]] | None = None) -> None:
        unknown = sorted(set(keywords) - set(DOMAINS))
        if unknown:
            raise ValueError(f"Keyword file contains domains that are not in DOMAINS: {unknown}")
        # domain -> keyword -> context words that cancel that keyword (e.g. Software "System Development" in "11 kV feeder" works)
        self._exclusions: dict[tuple[str, str], list[re.Pattern[str]]] = {
            (domain, keyword): [_word_pattern(w) for w in words if clean_title(w)]
            for domain, by_keyword in (exclusions or {}).items()
            for keyword, words in by_keyword.items()
        }
        self._patterns: dict[str, list[tuple[str, re.Pattern[str]]]] = {}
        for domain in DOMAINS:  # fixed order, so results are deterministic
            compiled = []
            for keyword in keywords.get(domain, []):
                if clean_title(keyword):
                    compiled.append((keyword, _word_pattern(keyword)))
            if compiled:
                self._patterns[domain] = compiled

    @property
    def domains(self) -> tuple[str, ...]:
        return tuple(self._patterns)

    def keyword_count(self) -> int:
        return sum(len(p) for p in self._patterns.values())

    def match(self, title: str | None) -> list[RuleMatch]:
        """Domains whose keywords occur in the title, with the keywords that matched."""
        text = clean_title(title)
        if not text:
            return []
        result: list[RuleMatch] = []
        for domain, patterns in self._patterns.items():
            hits = tuple(keyword for keyword, pattern in patterns if pattern.search(text) and not self._excluded(domain, keyword, text))
            if hits:
                result.append(RuleMatch(domain, hits))
        return result


    def _excluded(self, domain: str, keyword: str, text: str) -> bool:
        return any(p.search(text) for p in self._exclusions.get((domain, keyword), ()))


def _word_pattern(word: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![a-z0-9]){re.escape(clean_title(word))}(?![a-z0-9])")


def load_rules(path: Path = KEYWORDS_PATH) -> KeywordRules:
    """Notebook keywords (``domains``) plus later, documented ``additions`` and ``exclusions``."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    merged: dict[str, list[str]] = {domain: list(words) for domain, words in data["domains"].items()}
    for domain, words in data.get("additions", {}).get("domains", {}).items():
        merged.setdefault(domain, []).extend(w for w in words if w not in merged[domain])
    exclusions = {d: v for d, v in data.get("exclusions", {}).items() if not d.startswith("_")}
    return KeywordRules(merged, exclusions)


@lru_cache(maxsize=1)
def default_rules() -> KeywordRules:
    return load_rules()
