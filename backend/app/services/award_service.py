"""Contract award insights: who won similar work, at what value, by which method.

Data: the public e-GP eContracts (Awarded Contracts) list, imported with
``python -m app.cli import-awards``. The list names only the winner of each contract, so every
figure here describes past awards; nothing predicts who will win a tender.

All awards are kept in a small in-memory index (titles as TF-IDF vectors). It is rebuilt when the
number of awards or the highest award id changes, so a new import is picked up without a restart.
"""

from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass
from datetime import date

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.awards import OTHER_DOMAIN, AwardParseResult, quartiles
from app.domain.constants import DOMAINS
from app.domain.keyword_rules import default_rules
from app.core.errors import NotFoundError
from app.domain.text import clean_title
from app.models import ContractAward, Tender
from app.schemas.award import (
    AwardDataInfo,
    AwardOverviewOut,
    AwardImportOut,
    AwardOut,
    CompanyAwardProfileOut,
    DomainMarketOut,
    LabelCount,
    MarketInsightsOut,
    MethodCount,
    TenderAwardInsightsOut,
    ValueRange,
    WinnerCount,
)

SIMILAR_LIMIT = 8
MIN_SIMILARITY = 0.15
TOP_WINNERS = 5
HASH_BATCH = 500
PAST_ONLY_NOTE = "Past contracts awarded through e-GP. This shows who won similar work before; it does not predict who will win."


@dataclass(frozen=True, slots=True)
class _Award:
    id: int
    egp_tender_id: str
    title: str
    procuring_entity: str
    procurement_method: str
    district: str
    signing_date: date | None
    awarded_to: str
    winner_key: str
    value_bdt: float | None
    domains: tuple[str, ...]
    ministry: str = ""


class _Index:
    def __init__(self, awards: list[_Award]) -> None:
        self.awards = awards
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None
        titles = [clean_title(a.title) for a in awards]
        if any(titles):
            vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
            try:
                self.matrix = vectorizer.fit_transform(titles)
                self.vectorizer = vectorizer
            except ValueError:  # only stop words in every title: nothing to compare
                self.matrix = None

    def similar(self, title: str, limit: int, exclude: set[int]) -> list[tuple[_Award, float]]:
        if self.vectorizer is None or not clean_title(title):
            return []
        scores = linear_kernel(self.vectorizer.transform([clean_title(title)]), self.matrix).ravel()
        hits: list[tuple[_Award, float]] = []
        for i in np.argsort(scores)[::-1]:
            if scores[i] < MIN_SIMILARITY or len(hits) >= limit:
                break
            if self.awards[i].id not in exclude:
                hits.append((self.awards[i], float(scores[i])))
        return hits


_lock = threading.Lock()
_cache: tuple[tuple[int, int], _Index] | None = None


def _index(db: Session) -> _Index:
    global _cache  # noqa: PLW0603 - module-level cache
    count, max_id = db.execute(select(func.count(ContractAward.id), func.max(ContractAward.id))).one()
    key = (int(count or 0), int(max_id or 0))
    with _lock:
        if _cache is None or _cache[0] != key:
            rows = db.scalars(select(ContractAward).order_by(ContractAward.id)).all()
            rules = default_rules()

            def domains_of(r: ContractAward) -> tuple[str, ...]:
                # The award notebook labels with the released model (10 domains, else "Other"). For "Other",
                # use the keyword rules, which also know the domains added on 2026-12-06 (e.g. Food & Dietary Supplies).
                stored = tuple(d.strip() for d in r.domains.split(";") if d.strip()) or (OTHER_DOMAIN,)
                if stored == (OTHER_DOMAIN,):
                    return tuple(m.domain for m in rules.match(r.title)) or stored
                return stored

            awards = [
                _Award(
                    r.id, r.egp_tender_id, r.title, r.procuring_entity, r.procurement_method, r.district,
                    r.signing_date, r.awarded_to, r.winner_key, r.value_bdt,
                    domains_of(r),
                    r.ministry,
                )
                for r in rows
            ]
            _cache = (key, _Index(awards))
        return _cache[1]


def reset_cache() -> None:
    global _cache  # noqa: PLW0603
    with _lock:
        _cache = None


# --- import ------------------------------------------------------------------------------------


def import_awards(db: Session, parsed: AwardParseResult, source_file: str, dry_run: bool = False) -> AwardImportOut:
    """Insert awards not yet in the database (matched by row hash). Existing rows are never changed."""
    hashes = [r.row_hash for r in parsed.rows]
    existing: set[str] = set()
    for start in range(0, len(hashes), HASH_BATCH):
        chunk = hashes[start : start + HASH_BATCH]
        existing.update(db.scalars(select(ContractAward.row_hash).where(ContractAward.row_hash.in_(chunk))).all())
    new_rows = [r for r in parsed.rows if r.row_hash not in existing]
    if not dry_run and new_rows:
        db.add_all(
            ContractAward(
                row_hash=r.row_hash,
                egp_tender_id=r.egp_tender_id,
                title=r.title,
                ministry=r.ministry,
                procuring_entity=r.procuring_entity,
                procurement_method=r.procurement_method,
                district=r.district,
                signing_date=r.signing_date,
                awarded_to=r.awarded_to,
                winner_key=r.winner_key,
                value_bdt=r.value_bdt,
                domains="; ".join(r.domains),
                source_file=source_file[:255],
            )
            for r in new_rows
        )
        db.commit()
        reset_cache()
    return AwardImportOut(
        rows_read=len(parsed.rows) + parsed.duplicates_in_file + len(parsed.invalid),
        inserted=0 if dry_run else len(new_rows),
        already_present=len(existing),
        duplicates_in_file=parsed.duplicates_in_file,
        invalid_rows=len(parsed.invalid),
    )


# --- summaries ---------------------------------------------------------------------------------


def _data_info(index: _Index) -> AwardDataInfo:
    dates = [a.signing_date for a in index.awards if a.signing_date]
    return AwardDataInfo(total_awards=len(index.awards), first_signing_date=min(dates) if dates else None, last_signing_date=max(dates) if dates else None)


def _value_range(awards: list[_Award]) -> ValueRange | None:
    q = quartiles([a.value_bdt for a in awards if a.value_bdt is not None])
    return ValueRange(p25=round(q[0]), median=round(q[1]), p75=round(q[2])) if q else None


def _winners(awards: list[_Award], limit: int = TOP_WINNERS) -> list[WinnerCount]:
    by_key: dict[str, list[_Award]] = {}
    for a in awards:
        by_key.setdefault(a.winner_key, []).append(a)
    ranked = sorted(by_key.values(), key=lambda g: (-len(g), -sum(a.value_bdt or 0 for a in g), g[0].winner_key))
    out = []
    for group in ranked[:limit]:
        name = Counter(a.awarded_to for a in group).most_common(1)[0][0]
        out.append(WinnerCount(name=name, winner_key=group[0].winner_key, contracts=len(group), total_value_bdt=round(sum(a.value_bdt or 0 for a in group))))
    return out


def _methods(awards: list[_Award]) -> list[MethodCount]:
    counts = Counter(a.procurement_method for a in awards if a.procurement_method)
    return [MethodCount(method=m, contracts=c) for m, c in counts.most_common()]


def _out(a: _Award, similarity: float | None = None) -> AwardOut:
    return AwardOut(
        id=a.id, egp_tender_id=a.egp_tender_id, title=a.title, procuring_entity=a.procuring_entity,
        procurement_method=a.procurement_method, district=a.district, signing_date=a.signing_date,
        awarded_to=a.awarded_to, winner_key=a.winner_key, value_bdt=a.value_bdt, domains=list(a.domains),
        similarity=None if similarity is None else round(similarity, 3),
    )


def similar_to_title(db: Session, title: str, limit: int = SIMILAR_LIMIT, exclude_tender_id: str | None = None) -> list[tuple[_Award, float]]:
    index = _index(db)
    exclude = {a.id for a in index.awards if exclude_tender_id and a.egp_tender_id == exclude_tender_id}
    return index.similar(title, limit, exclude)


def tender_insights(db: Session, tender: Tender, limit: int = SIMILAR_LIMIT) -> TenderAwardInsightsOut:
    index = _index(db)
    own = [a for a in index.awards if a.egp_tender_id == tender.egp_tender_id]
    hits = index.similar(tender.canonical_title, limit, {a.id for a in own})
    similar = [a for a, _ in hits]
    if not index.awards:
        note = "No award data has been imported yet."
    elif not similar:
        note = "No similar past contracts were found in the award data. " + PAST_ONLY_NOTE
    else:
        note = f"Based on {len(similar)} similar contracts. " + PAST_ONLY_NOTE
    return TenderAwardInsightsOut(
        own_awards=[_out(a) for a in own],
        similar_awards=[_out(a, s) for a, s in hits],
        typical_value=_value_range(similar),
        frequent_winners=[w for w in _winners(similar) if w.contracts >= 1],
        methods=_methods(similar),
        data=_data_info(index),
        note=note,
    )


def domain_market(awards: list[_Award], domain: str) -> DomainMarketOut:
    rows = [a for a in awards if domain in a.domains]
    winners = _winners(rows, limit=len(rows) or 1)
    top5 = sum(w.contracts for w in winners[:TOP_WINNERS])
    return DomainMarketOut(
        domain=domain,
        contracts=len(rows),
        companies=len({a.winner_key for a in rows}),
        typical_value=_value_range(rows),
        top5_share=round(top5 / len(rows), 3) if rows else 0.0,
        top_winners=winners[:TOP_WINNERS],
        methods=_methods(rows),
    )


def market_insights(db: Session, domains: list[str] | None = None) -> MarketInsightsOut:
    """Market summary per domain. Without domains: every domain that has awards, largest first."""
    index = _index(db)
    wanted = [d for d in (domains or []) if d in DOMAINS or d == OTHER_DOMAIN]
    if not wanted:
        wanted = list(DOMAINS)
    summaries = [domain_market(index.awards, d) for d in wanted]
    if not domains:
        summaries = sorted((s for s in summaries if s.contracts), key=lambda s: -s.contracts)
    note = "No award data has been imported yet." if not index.awards else PAST_ONLY_NOTE
    return MarketInsightsOut(domains=summaries, data=_data_info(index), note=note)


COMPANY_AWARD_LIMIT = 25


def _labels(values: list[str], limit: int = 5) -> list[LabelCount]:
    return [LabelCount(label=v, contracts=c) for v, c in Counter(v for v in values if v).most_common(limit)]


def company_profile(db: Session, winner_key: str) -> CompanyAwardProfileOut:
    """Every award of one winner (grouped by normalised name), most recent first."""
    index = _index(db)
    key = winner_key.strip().lower()
    rows = [a for a in index.awards if a.winner_key == key]
    if not rows:
        raise NotFoundError("No contract awards found for this company.")
    rows.sort(key=lambda a: (a.signing_date or date.min, a.id), reverse=True)
    spellings = Counter(a.awarded_to for a in rows).most_common()
    dates = [a.signing_date for a in rows if a.signing_date]
    return CompanyAwardProfileOut(
        name=spellings[0][0],
        winner_key=key,
        other_spellings=[s for s, _ in spellings[1:]],
        contracts=len(rows),
        total_value_bdt=round(sum(a.value_bdt or 0 for a in rows)),
        typical_value=_value_range(rows),
        first_signing_date=min(dates) if dates else None,
        last_signing_date=max(dates) if dates else None,
        domains=_labels([d for a in rows for d in a.domains], limit=11),
        procuring_entities=_labels([a.procuring_entity for a in rows]),
        districts=_labels([a.district for a in rows]),
        methods=_methods(rows),
        awards=[_out(a) for a in rows[:COMPANY_AWARD_LIMIT]],
        data=_data_info(index),
        note="Contracts this company won through e-GP in the imported award list. Bids it lost are not published, so this is not a success rate.",
    )


#: Contract value bands (BDT) shown on the Market Insights page, smallest first.
VALUE_BANDS: tuple[tuple[str, float, float], ...] = (
    ("Under 1 lakh", 0, 1e5),
    ("1–5 lakh", 1e5, 5e5),
    ("5–25 lakh", 5e5, 25e5),
    ("25 lakh – 1 crore", 25e5, 1e7),
    ("Over 1 crore", 1e7, float("inf")),
)


def _filter(awards: list[_Award], domain: str | None = None, q: str | None = None) -> list[_Award]:
    rows = [a for a in awards if domain in a.domains] if domain else list(awards)
    term = (q or "").strip().lower()
    if term:
        rows = [a for a in rows if term in a.title.lower() or term in a.awarded_to.lower() or term in a.procuring_entity.lower() or term == a.egp_tender_id]
    return rows


def overview(db: Session, domain: str | None = None) -> AwardOverviewOut:
    index = _index(db)
    domain = domain if domain in DOMAINS or domain == OTHER_DOMAIN else None
    rows = _filter(index.awards, domain)
    winners = _winners(rows, limit=len(rows) or 1)
    bands = [LabelCount(label=label, contracts=sum(1 for a in rows if a.value_bdt is not None and low <= a.value_bdt < high)) for label, low, high in VALUE_BANDS]
    return AwardOverviewOut(
        domain=domain,
        contracts=len(rows),
        companies=len({a.winner_key for a in rows}),
        total_value_bdt=round(sum(a.value_bdt or 0 for a in rows)),
        typical_value=_value_range(rows),
        top5_share=round(sum(w.contracts for w in winners[:TOP_WINNERS]) / len(rows), 3) if rows else 0.0,
        value_bands=bands,
        methods=_methods(rows),
        domains=_labels([d for a in rows for d in a.domains], limit=11),
        top_winners=winners[:10],
        ministries=_labels([a.ministry.split(" | ")[0] for a in rows], limit=8),
        districts=_labels([a.district for a in rows], limit=8),
        data=_data_info(index),
        note="No award data has been imported yet." if not index.awards else PAST_ONLY_NOTE,
    )


def list_awards(db: Session, q: str | None = None, domain: str | None = None, page: int = 1, page_size: int = 20) -> tuple[int, list[AwardOut]]:
    """Awards matching a title / company / procuring-entity search, most recent first."""
    rows = _filter(_index(db).awards, domain, q)
    rows.sort(key=lambda a: (a.signing_date or date.min, a.id), reverse=True)
    start = (max(page, 1) - 1) * page_size
    return len(rows), [_out(a) for a in rows[start : start + page_size]]


def list_winners(db: Session, q: str | None = None, domain: str | None = None, limit: int = 20) -> list[WinnerCount]:
    """Winning companies ranked by contracts won; ``q`` filters by company name."""
    rows = _filter(_index(db).awards, domain)
    term = (q or "").strip().lower()
    if term:
        rows = [a for a in rows if term in a.awarded_to.lower() or term in a.winner_key]
    return _winners(rows, limit=limit)
