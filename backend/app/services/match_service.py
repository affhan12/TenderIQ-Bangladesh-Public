"""Eligibility availability, checks and match-result history."""

from __future__ import annotations

from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.domain.constants import REVIEWED_STATUSES, RequirementSetStatus, ReviewStatus
from app.domain.matching import (
    CompanyFacts,
    CredentialFact,
    DocumentFact,
    FinancialFact,
    ProjectFact,
    RequirementFact,
    in_matching_scope,
    run_matching,
)
from app.models import Company, CompanyRequirementReview, Tender, TenderMatch, TenderMatchCheck, TenderRequirement, User
from app.schemas.match import EligibilityAvailability, MatchCheckOut, MatchResultOut

from .activity import log_company, short
from .tender_service import effective_domains, get_tender, tender_status, to_brief

RULES_VERSION = "1"


SELF_BASIS_NOTE = "Based on requirements you reviewed yourself (not verified by an administrator)."
SELF_DISCLAIMER = (
    "Preliminary result based on the company profile and requirements the company reviewed itself from the tender PDF; "
    "an administrator has not verified them. It does not guarantee eligibility or tender success; confirm against the official tender document."
)


def self_review_rows(db: Session, company: Company, tender: Tender) -> list[tuple[TenderRequirement, CompanyRequirementReview | None]]:
    """Requirements of the tender (not rejected by the administrator) with this company's own decision, if any."""
    rows = db.execute(
        select(TenderRequirement, CompanyRequirementReview)
        .outerjoin(CompanyRequirementReview, and_(CompanyRequirementReview.requirement_id == TenderRequirement.id, CompanyRequirementReview.company_id == company.id))
        .where(TenderRequirement.tender_id == tender.id, TenderRequirement.review_status != ReviewStatus.REJECTED.value)
        .order_by(TenderRequirement.id)
    ).all()
    return [(r, rv) for r, rv in rows]


def self_review_ready(rows: list[tuple[TenderRequirement, CompanyRequirementReview | None]]) -> bool:
    return bool(rows) and all(rv is not None for _, rv in rows) and any(rv is not None and rv.decision == "approved" for _, rv in rows)


def availability(db: Session, tender: Tender, company: Company | None = None, *, verified: bool = True) -> EligibilityAvailability:
    if not in_matching_scope(effective_domains(tender)):
        return EligibilityAvailability(available=False, reason="out_of_scope_domain", message="This tender has no domain yet. An administrator sets one in Tender Management before eligibility can be checked.")
    if tender_status(tender) == "closed":
        return EligibilityAvailability(available=False, reason="tender_closed", message="This tender has closed.")
    if not verified:
        return EligibilityAvailability(
            available=False,
            reason="company_not_verified",
            message="Your company is not verified yet. Upload your trade licence and TIN certificate under Documents; an administrator will review them.",
        )
    reviewed = db.scalar(select(func.count(TenderRequirement.id)).where(TenderRequirement.tender_id == tender.id, TenderRequirement.review_status.in_([s.value for s in REVIEWED_STATUSES])))
    if tender.requirement_set_status == RequirementSetStatus.COMPLETE.value and reviewed:
        return EligibilityAvailability(available=True, basis="admin")
    if company is not None and self_review_ready(self_review_rows(db, company, tender)):
        return EligibilityAvailability(available=True, basis="self", self_review_possible=True)
    return EligibilityAvailability(
        available=False,
        reason="requirements_not_reviewed",
        message="The administrator has not finished reviewing this tender's requirements yet. You can upload the tender PDF and review the requirements yourself, or ask the administrator to review them.",
        self_review_possible=True,
    )


def company_facts(company: Company) -> CompanyFacts:
    return CompanyFacts(
        year_established=company.year_established,
        projects=[ProjectFact(p.id, p.title, p.domain, p.contract_value_bdt, p.end_date) for p in company.projects],
        financials=[FinancialFact(f.id, f.fiscal_year, f.turnover_bdt, f.liquid_assets_bdt) for f in company.financials],
        credentials=[CredentialFact(x.id, x.credential_type, x.name, x.expiry_date) for x in company.credentials],
        documents=[DocumentFact(d.id, d.file_purpose) for d in company.documents],
    )


def _to_out(db: Session, match: TenderMatch, tender: Tender | None = None) -> MatchResultOut:
    tender = tender or get_tender(db, match.tender_id)
    return MatchResultOut(
        id=match.id,
        tender_id=match.tender_id,
        tender=to_brief(tender),
        label=match.label,
        summary=match.summary,
        computed_at=match.computed_at,
        basis=match.basis,
        **({"disclaimer": SELF_DISCLAIMER} if match.basis == "self" else {}),
        checks=[
            MatchCheckOut(
                id=c.id,
                requirement_id=c.requirement_id,
                requirement_label=c.requirement_label,
                mandatory=c.mandatory,
                outcome=c.outcome,
                evidence_quality=c.evidence_quality,
                company_evidence=c.company_evidence,
                evidence_ref=c.evidence_ref,
                explanation=c.explanation,
                source_page=c.source_page,
            )
            for c in match.checks
        ],
    )


def check_eligibility(db: Session, company: Company, actor: User, tender_id: int | str, today: date | None = None) -> MatchResultOut:
    tender = get_tender(db, tender_id)
    avail = availability(db, tender, company)
    if not avail.available:
        raise ConflictError(avail.message or "Eligibility check is not available.", code=avail.reason or "not_available")
    if avail.basis == "self":
        facts = [
            RequirementFact(r.id, r.req_type, r.label, rv.value_num if rv.value_num is not None else r.value_num, r.mandatory, ReviewStatus.APPROVED.value, r.source_page)
            for r, rv in self_review_rows(db, company, tender)
            if rv is not None and rv.decision == "approved"
        ]
    else:
        requirements = list(db.scalars(select(TenderRequirement).where(TenderRequirement.tender_id == tender.id).order_by(TenderRequirement.id)))
        facts = [RequirementFact(r.id, r.req_type, r.label, r.value_num, r.mandatory, r.review_status, r.source_page) for r in requirements]
    outcome = run_matching(facts, company_facts(company), today or date.today(), effective_domains(tender))
    summary = f"{SELF_BASIS_NOTE} {outcome.summary}" if avail.basis == "self" else outcome.summary
    match = TenderMatch(
        company_id=company.id, tender_id=tender.id, label=outcome.label.value, summary=summary[:500], rules_version=RULES_VERSION, computed_by=actor.id, basis=avail.basis or "admin"
    )
    match.checks = [
        TenderMatchCheck(
            requirement_id=c.requirement_id,
            requirement_label=c.requirement_label[:500],
            mandatory=c.mandatory,
            outcome=c.outcome.value,
            evidence_quality=c.evidence_quality.value,
            company_evidence=c.company_evidence,
            evidence_ref=c.evidence_ref,
            explanation=c.explanation,
            source_page=c.source_page,
        )
        for c in outcome.checks
    ]
    db.add(match)
    log_company(db, company.id, actor.id, "eligibility_checked", f"Eligibility checked: {short(tender.canonical_title)}")
    db.commit()
    db.refresh(match)
    return _to_out(db, match, tender)


def latest_results(db: Session, company: Company, tender_id: int | None = None) -> list[MatchResultOut]:
    """Most recent result per tender (newest first)."""
    latest = select(func.max(TenderMatch.id)).where(TenderMatch.company_id == company.id).group_by(TenderMatch.tender_id)
    stmt = select(TenderMatch).where(TenderMatch.id.in_(latest))
    if tender_id is not None:
        stmt = stmt.where(TenderMatch.tender_id == tender_id)
    rows = db.scalars(stmt.order_by(TenderMatch.computed_at.desc(), TenderMatch.id.desc())).all()
    return [_to_out(db, m) for m in rows]


def history(db: Session, company: Company, tender_id: int) -> list[MatchResultOut]:
    rows = db.scalars(select(TenderMatch).where(TenderMatch.company_id == company.id, TenderMatch.tender_id == tender_id).order_by(TenderMatch.computed_at.desc(), TenderMatch.id.desc())).all()
    return [_to_out(db, m) for m in rows]
