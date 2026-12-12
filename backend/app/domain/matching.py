"""Transparent, rule-based preliminary eligibility matching (pure Python).

Business rules (approved proposal, FR-9):

* Only administrator-reviewed requirements (``approved`` or ``edited``) are checked.
* Missing company information is reported as ``missing`` and never becomes ``fail``.
* Figures the company typed in are self-reported; meeting a threshold with self-reported
  data only gives ``unverified``. An uploaded supporting document is recorded as
  ``proof_uploaded`` — it is *not* independently verified.
* Result label: any mandatory ``fail`` → Not Eligible (preliminary);
  otherwise any mandatory ``missing``/``unverified`` → Possibly Relevant; otherwise Relevant.
* Every check carries the evidence (which company record) and an explanation.

This is a preliminary aid. It does not guarantee procurement eligibility.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .constants import (
    CREDENTIAL_FOR_PURPOSE,
    MATCHING_DOMAINS,
    REVIEWED_STATUSES,
    CheckOutcome,
    CredentialType,
    EvidenceQuality,
    FilePurpose,
    MatchLabel,
    RequirementType,
)


def format_bdt(value: Decimal | float | int) -> str:
    """BDT with South Asian digit grouping, e.g. BDT 1,25,00,000."""
    n = round(Decimal(value))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return f"BDT {'-' if n < 0 else ''}{s}"


# --------------------------------------------------------------------------- inputs


@dataclass(slots=True, frozen=True)
class ProjectFact:
    id: int
    title: str
    domain: str
    contract_value_bdt: Decimal
    end_date: date


@dataclass(slots=True, frozen=True)
class FinancialFact:
    id: int
    fiscal_year: str
    turnover_bdt: Decimal
    liquid_assets_bdt: Decimal


@dataclass(slots=True, frozen=True)
class CredentialFact:
    id: int
    credential_type: str
    name: str
    expiry_date: date | None


@dataclass(slots=True, frozen=True)
class DocumentFact:
    id: int
    file_purpose: str


@dataclass(slots=True)
class CompanyFacts:
    year_established: int | None
    projects: list[ProjectFact] = field(default_factory=list)
    financials: list[FinancialFact] = field(default_factory=list)
    credentials: list[CredentialFact] = field(default_factory=list)
    documents: list[DocumentFact] = field(default_factory=list)

    def document_for(self, purpose: FilePurpose) -> DocumentFact | None:
        return next((d for d in self.documents if d.file_purpose == purpose), None)


@dataclass(slots=True, frozen=True)
class RequirementFact:
    id: int
    req_type: str
    label: str
    value_num: Decimal | None
    mandatory: bool
    review_status: str
    source_page: int | None


# -------------------------------------------------------------------------- outputs


@dataclass(slots=True)
class CheckResult:
    requirement_id: int
    requirement_label: str
    mandatory: bool
    outcome: CheckOutcome
    evidence_quality: EvidenceQuality
    company_evidence: str
    evidence_ref: str | None
    explanation: str
    source_page: int | None


@dataclass(slots=True)
class MatchOutcome:
    label: MatchLabel
    checks: list[CheckResult]
    summary: str


# --------------------------------------------------------------------------- rules


def _check(
    req: RequirementFact,
    outcome: CheckOutcome,
    quality: EvidenceQuality,
    evidence: str,
    ref: str | None,
    explanation: str,
) -> CheckResult:
    return CheckResult(req.id, req.label, req.mandatory, outcome, quality, evidence, ref, explanation, req.source_page)


def _experience(req: RequirementFact, c: CompanyFacts, today: date) -> CheckResult:
    need = int(req.value_num or 0)
    if not c.year_established:
        return _check(req, CheckOutcome.MISSING, EvidenceQuality.NONE, "Year established not provided", None, "Add the year your company was established to the profile.")
    years = today.year - c.year_established
    evidence = f"{years} years in business (established {c.year_established}, self-reported)"
    if years < need:
        return _check(
            req, CheckOutcome.FAIL, EvidenceQuality.SELF_REPORTED, evidence, "company.year_established", f"Requires at least {need} years in business. Based on self-reported data — preliminary."
        )
    # Years in business is a profile fact; the trade licence is the usual proof.
    proof = c.document_for(FilePurpose.TRADE_LICENCE)
    if proof:
        return _check(
            req,
            CheckOutcome.PASS,
            EvidenceQuality.PROOF_UPLOADED,
            evidence,
            "company.year_established",
            f"Meets the minimum of {need} years. A trade licence copy is uploaded (not independently verified).",
        )
    return _check(
        req,
        CheckOutcome.UNVERIFIED,
        EvidenceQuality.SELF_REPORTED,
        evidence,
        "company.year_established",
        f"Meets the minimum of {need} years on self-reported data. Upload a trade licence to support it.",
    )


def _similar_contract(req: RequirementFact, c: CompanyFacts, tender_domains: Collection[str] | None = None) -> CheckResult:
    """Similar work = the company's completed projects in one of the tender's domains (any project if none given)."""
    need = req.value_num or Decimal(0)
    relevant = [p for p in c.projects if tender_domains is None or p.domain in tender_domains]
    if not relevant:
        which = ", ".join(sorted(tender_domains)) if tender_domains else "any domain"
        return _check(
            req, CheckOutcome.MISSING, EvidenceQuality.NONE, f"No completed projects in {which} in the profile", None, f"Add completed contracts in {which} to the company profile."
        )
    best = max(relevant, key=lambda p: p.contract_value_bdt)
    evidence = f"{best.title}: {format_bdt(best.contract_value_bdt)} (completed {best.end_date.isoformat()}, self-reported)"
    ref = f"company_projects:{best.id}"
    if best.contract_value_bdt < need:
        return _check(req, CheckOutcome.FAIL, EvidenceQuality.SELF_REPORTED, evidence, ref, f"Requires a similar contract of at least {format_bdt(need)}. Based on self-reported data — preliminary.")
    proof = c.document_for(FilePurpose.EXPERIENCE_CERTIFICATE)
    if proof:
        return _check(req, CheckOutcome.PASS, EvidenceQuality.PROOF_UPLOADED, evidence, ref, "Meets the contract value. A completion certificate is uploaded (not independently verified).")
    return _check(req, CheckOutcome.UNVERIFIED, EvidenceQuality.SELF_REPORTED, evidence, ref, "Meets the contract value on self-reported data. Upload a completion certificate to support it.")


def _financial(req: RequirementFact, c: CompanyFacts) -> CheckResult:
    need = req.value_num or Decimal(0)
    if not c.financials:
        return _check(req, CheckOutcome.MISSING, EvidenceQuality.NONE, "No financial years in the profile", None, "Add financial information to the company profile.")
    recent = sorted(c.financials, key=lambda f: f.fiscal_year, reverse=True)[:3]
    if req.req_type == RequirementType.TURNOVER:
        value = sum((f.turnover_bdt for f in recent), Decimal(0)) / len(recent)
        what = f"Average annual turnover over {len(recent)} year(s)"
        ref = "company_financials:" + ",".join(str(f.id) for f in recent)
    else:
        value = recent[0].liquid_assets_bdt
        what = f"Liquid assets (FY {recent[0].fiscal_year})"
        ref = f"company_financials:{recent[0].id}"
    evidence = f"{what}: {format_bdt(value)} (self-reported)"
    if value < need:
        return _check(req, CheckOutcome.FAIL, EvidenceQuality.SELF_REPORTED, evidence, ref, f"Requires at least {format_bdt(need)}. Based on self-reported figures — preliminary.")
    if c.document_for(FilePurpose.FINANCIAL_STATEMENT):
        return _check(req, CheckOutcome.PASS, EvidenceQuality.PROOF_UPLOADED, evidence, ref, "Meets the threshold. An audited financial statement is uploaded (not independently verified).")
    return _check(req, CheckOutcome.UNVERIFIED, EvidenceQuality.SELF_REPORTED, evidence, ref, "Meets the threshold on self-reported figures. Upload an audited financial statement to support it.")


_TOKEN_RE = re.compile(r"[a-z0-9/]{3,}")
_NUMBER_RE = re.compile(r"\d{3,}")
_GENERIC = {"valid", "certificate", "certification", "certified", "the", "and", "with", "iso", "iec", "registration"}


def _certification_matches(name: str, label: str) -> bool:
    """Match a company certification to a requirement label.

    Numbered standards must match exactly (ISO 9001 does not satisfy ISO 27001).
    Otherwise at least one meaningful word must appear in the credential name.
    """
    label_l, name_l = label.lower(), name.lower()
    numbers = set(_NUMBER_RE.findall(label_l))
    if numbers:
        return numbers <= set(_NUMBER_RE.findall(name_l))
    tokens = {t for t in _TOKEN_RE.findall(label_l) if t not in _GENERIC}
    return bool(tokens) and any(t in name_l for t in tokens)


def _credential(req: RequirementFact, c: CompanyFacts, today: date) -> CheckResult:
    ctype = CredentialType(req.req_type)
    candidates = [x for x in c.credentials if x.credential_type == ctype]
    if ctype == CredentialType.CERTIFICATION:
        candidates = [x for x in candidates if _certification_matches(x.name, req.label)]
    if not candidates:
        return _check(req, CheckOutcome.MISSING, EvidenceQuality.NONE, "Not found in the profile", None, "Add this credential to the company profile if your company holds it.")
    valid = [x for x in candidates if x.expiry_date is None or x.expiry_date >= today]
    if not valid:
        expired = candidates[0]
        return _check(
            req, CheckOutcome.FAIL, EvidenceQuality.SELF_REPORTED, f"{expired.name} expired {expired.expiry_date}", f"company_credentials:{expired.id}", "The credential in the profile has expired."
        )
    cred = valid[0]
    purpose = next((p for p, t in CREDENTIAL_FOR_PURPOSE.items() if t == ctype), None)
    proof = c.document_for(purpose) if purpose else None
    if proof:
        return _check(
            req,
            CheckOutcome.PASS,
            EvidenceQuality.PROOF_UPLOADED,
            f"{cred.name} (copy uploaded)",
            f"company_credentials:{cred.id};company_documents:{proof.id}",
            "Credential present and a copy is uploaded (not independently verified).",
        )
    return _check(req, CheckOutcome.UNVERIFIED, EvidenceQuality.SELF_REPORTED, f"{cred.name} (self-reported)", f"company_credentials:{cred.id}", "Upload a copy in Company Documents to support it.")


def evaluate_requirement(req: RequirementFact, company: CompanyFacts, today: date, tender_domains: Collection[str] | None = None) -> CheckResult:
    """Evaluate one reviewed requirement against the company facts."""
    rtype = RequirementType(req.req_type)
    if rtype == RequirementType.EXPERIENCE_YEARS:
        return _experience(req, company, today)
    if rtype == RequirementType.SIMILAR_CONTRACT:
        return _similar_contract(req, company, tender_domains)
    if rtype in (RequirementType.TURNOVER, RequirementType.LIQUID_ASSETS):
        return _financial(req, company)
    return _credential(req, company, today)


_SUMMARIES = {
    MatchLabel.RELEVANT: "Every mandatory requirement passed with uploaded supporting documents (not independently verified).",
    MatchLabel.POSSIBLY_RELEVANT: "No mandatory requirement failed, but some information is missing or only self-reported.",
    MatchLabel.NOT_ELIGIBLE: "At least one mandatory requirement failed based on the company profile. This is preliminary and may rest on self-reported data.",
}


def run_matching(requirements: list[RequirementFact], company: CompanyFacts, today: date, tender_domains: Collection[str] | None = None) -> MatchOutcome:
    """Run preliminary matching for one company against one tender's requirement set.

    ``tender_domains``: the tender's effective domains; "similar contract" counts only projects in them.
    """
    reviewed = [r for r in requirements if r.review_status in REVIEWED_STATUSES]
    if not reviewed:
        raise ValueError("No administrator-reviewed requirements to check.")
    checks = [evaluate_requirement(r, company, today, tender_domains) for r in reviewed]
    mandatory = [c for c in checks if c.mandatory]
    if any(c.outcome == CheckOutcome.FAIL for c in mandatory):
        label = MatchLabel.NOT_ELIGIBLE
    elif any(c.outcome in (CheckOutcome.MISSING, CheckOutcome.UNVERIFIED) for c in mandatory):
        label = MatchLabel.POSSIBLY_RELEVANT
    else:
        label = MatchLabel.RELEVANT
    return MatchOutcome(label=label, checks=checks, summary=_SUMMARIES[label])


def in_matching_scope(effective_domains: list[str]) -> bool:
    """A tender is in scope when it has at least one domain covered by matching (every domain since 2026-12-06)."""
    return any(d in MATCHING_DOMAINS for d in effective_domains)
