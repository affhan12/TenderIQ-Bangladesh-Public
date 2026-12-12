from decimal import Decimal

from app.domain.constants import RequirementType
from app.domain.requirement_extraction import propose_requirements

PAGE_12 = """
ELIGIBILITY OF TENDERERS
1. The Tenderer shall have a minimum of 5 (five) years of general experience in software development.
2. The Tenderer shall have completed at least one (1) contract of similar nature with value not less than Tk. 50.00 lac within the last 5 years.
3. Minimum average annual turnover of Tk. 2.00 crore in the last 3 years.
"""
PAGE_13 = """
4. The Tenderer shall have liquid assets or working capital of at least BDT 5,000,000.
5. Up-to-date Trade Licence, e-TIN certificate and VAT registration certificate must be submitted.
6. ISO/IEC 27001:2013 certification is preferable.
"""


def test_proposes_expected_requirements_with_pages_and_sources():
    props = propose_requirements([(12, PAGE_12), (13, PAGE_13)])
    by_type = {p.req_type: p for p in props}
    assert by_type[RequirementType.EXPERIENCE_YEARS].value_num == Decimal(5)
    assert by_type[RequirementType.EXPERIENCE_YEARS].source_page == 12
    assert by_type[RequirementType.SIMILAR_CONTRACT].value_num == Decimal("5000000.00")
    assert by_type[RequirementType.TURNOVER].value_num == Decimal("20000000.00")
    assert by_type[RequirementType.LIQUID_ASSETS].value_num == Decimal(5_000_000)
    assert by_type[RequirementType.LIQUID_ASSETS].source_page == 13
    for t in (RequirementType.TRADE_LICENCE, RequirementType.TAX_CERTIFICATE, RequirementType.VAT_REGISTRATION):
        assert t in by_type
    iso = by_type[RequirementType.CERTIFICATION]
    assert iso.label == "ISO 27001 certification" and iso.mandatory is False
    assert "Trade Licence" in by_type[RequirementType.TRADE_LICENCE].source_text


def test_duplicates_keep_first_page_and_empty_pages_are_ignored():
    props = propose_requirements([(1, ""), (2, "A valid trade licence is required."), (5, "Submit the trade licence.")])
    assert len(props) == 1 and props[0].source_page == 2


def test_no_false_positive_on_plain_text():
    assert propose_requirements([(1, "The office is open from 9 am to 5 pm. Contact the procuring entity.")]) == []
