from datetime import date
from decimal import Decimal

import pytest

from app.domain.constants import CheckOutcome, EvidenceQuality, MatchLabel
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

TODAY = date(2026, 11, 15)


def req(i, rtype, value=None, mandatory=True, status="approved", label=None):
    return RequirementFact(i, rtype, label or rtype, Decimal(value) if value is not None else None, mandatory, status, 3)


def company(**kw):
    base = dict(
        year_established=2016,
        projects=[ProjectFact(1, "Accounting software", "Software", Decimal(8_500_000), date(2025, 6, 30))],
        financials=[
            FinancialFact(1, "2023-24", Decimal(32_000_000), Decimal(8_000_000)),
            FinancialFact(2, "2024-25", Decimal(38_000_000), Decimal(9_500_000)),
        ],
        credentials=[CredentialFact(1, "trade_licence", "Trade licence (DNCC)", date(2027, 6, 30))],
        documents=[],
    )
    base.update(kw)
    return CompanyFacts(**base)


def outcome(result, rid):
    return next(c for c in result.checks if c.requirement_id == rid)


def test_missing_information_is_never_a_failure():
    result = run_matching([req(1, "experience_years", 5), req(2, "turnover", 1)], company(year_established=None, financials=[]), TODAY)
    assert [c.outcome for c in result.checks] == [CheckOutcome.MISSING, CheckOutcome.MISSING]
    assert result.label == MatchLabel.POSSIBLY_RELEVANT


def test_self_reported_data_is_unverified_until_proof_uploaded():
    reqs = [req(1, "turnover", 20_000_000)]
    first = run_matching(reqs, company(), TODAY)
    assert outcome(first, 1).outcome == CheckOutcome.UNVERIFIED
    assert outcome(first, 1).evidence_quality == EvidenceQuality.SELF_REPORTED
    assert "self-reported" in outcome(first, 1).company_evidence
    with_proof = run_matching(reqs, company(documents=[DocumentFact(9, "financial_statement")]), TODAY)
    check = outcome(with_proof, 1)
    assert check.outcome == CheckOutcome.PASS
    assert check.evidence_quality == EvidenceQuality.PROOF_UPLOADED
    assert "not independently verified" in check.explanation
    assert with_proof.label == MatchLabel.RELEVANT


def test_mandatory_failure_gives_preliminary_not_eligible():
    result = run_matching([req(1, "turnover", 100_000_000), req(2, "trade_licence")], company(), TODAY)
    assert outcome(result, 1).outcome == CheckOutcome.FAIL
    assert result.label == MatchLabel.NOT_ELIGIBLE
    assert "preliminary" in result.summary


def test_optional_failure_does_not_change_label():
    docs = [DocumentFact(1, "trade_licence")]
    result = run_matching([req(1, "liquid_assets", 50_000_000, mandatory=False), req(2, "trade_licence")], company(documents=docs), TODAY)
    assert outcome(result, 1).outcome == CheckOutcome.FAIL
    assert result.label == MatchLabel.RELEVANT


def test_unreviewed_requirements_are_ignored():
    reqs = [req(1, "turnover", 999_000_000, status="proposed"), req(2, "trade_licence", status="rejected"), req(3, "experience_years", 3, status="edited")]
    result = run_matching(reqs, company(), TODAY)
    assert [c.requirement_id for c in result.checks] == [3]


def test_no_reviewed_requirements_is_an_error():
    with pytest.raises(ValueError):
        run_matching([req(1, "turnover", 1, status="proposed")], company(), TODAY)


def test_expired_credential_fails_and_certification_name_must_match():
    expired = company(credentials=[CredentialFact(1, "trade_licence", "Old licence", date(2024, 1, 1))])
    assert outcome(run_matching([req(1, "trade_licence")], expired, TODAY), 1).outcome == CheckOutcome.FAIL
    iso = company(credentials=[CredentialFact(2, "certification", "ISO 9001:2015", None)])
    result = run_matching([req(1, "certification", label="ISO 27001 certification")], iso, TODAY)
    assert outcome(result, 1).outcome == CheckOutcome.MISSING


def test_similar_contract_uses_projects_in_the_tenders_domains_and_links_evidence():
    facts = company(projects=[ProjectFact(5, "Road works", "Construction & Civil Works", Decimal(90_000_000), date(2024, 1, 1))])
    result = run_matching([req(1, "similar_contract", 5_000_000)], facts, TODAY, ["Software"])
    assert outcome(result, 1).outcome == CheckOutcome.MISSING and "Software" in outcome(result, 1).company_evidence
    road = run_matching([req(1, "similar_contract", 5_000_000)], facts, TODAY, ["Construction & Civil Works"])
    assert outcome(road, 1).outcome == CheckOutcome.UNVERIFIED  # meets the value on self-reported data
    ok = run_matching([req(1, "similar_contract", 5_000_000)], company(documents=[DocumentFact(3, "experience_certificate")]), TODAY, ["Software", "IT Services"])
    check = outcome(ok, 1)
    assert check.outcome == CheckOutcome.PASS and check.evidence_ref == "company_projects:1"


def test_every_check_has_explanation_and_page():
    result = run_matching([req(1, "experience_years", 20), req(2, "vat_registration")], company(), TODAY)
    for c in result.checks:
        assert c.explanation and c.company_evidence and c.source_page == 3


def test_scope():
    assert in_matching_scope(["Hardware", "Software"])
    assert in_matching_scope(["Food & Dietary Supplies"])  # every domain since 2026-12-06
    assert not in_matching_scope([])  # a tender without a domain cannot be matched


def test_certification_numbers_must_match_exactly():
    iso = company(credentials=[CredentialFact(2, "certification", "ISO/IEC 27001:2013", None)], documents=[DocumentFact(4, "certification")])
    result = run_matching([req(1, "certification", label="ISO 27001 certification")], iso, TODAY)
    assert outcome(result, 1).outcome == CheckOutcome.PASS
    btrc = company(credentials=[CredentialFact(3, "certification", "BTRC bulk SMS licence", None)])
    result = run_matching([req(1, "certification", label="BTRC bulk SMS licence")], btrc, TODAY)
    assert outcome(result, 1).outcome == CheckOutcome.UNVERIFIED
