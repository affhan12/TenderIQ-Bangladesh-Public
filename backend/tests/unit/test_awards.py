"""Award CSV parsing and helpers (pure Python, no database)."""

import pytest

from app.domain.awards import normalize_company, parse_amount, parse_award_csv, parse_date, parse_domains, quartiles

HEADER = "tender_id,title,procuring_entity,method,district,signing_date,awarded_to,value_bdt,domain,ministry\n"


def test_company_names_are_grouped_across_spellings():
    assert normalize_company("M/S. Smart Technologies (BD) Ltd.") == "smart technologies (bd) ltd"
    assert normalize_company("SMART TECHNOLOGIES (BD) LIMITED") == "smart technologies (bd) ltd"
    assert normalize_company("M/s Friends Enterprise") == "friends enterprise"
    assert normalize_company("Messrs. A & B Traders") == "a and b traders"
    assert normalize_company(None) == ""


def test_values_dates_and_domains():
    assert parse_amount("8,60,000.50") == 860000.5
    assert parse_amount("") is None and parse_amount("n/a") is None and parse_amount("-5") is None
    assert str(parse_date("2026-12-03")) == "2026-12-03"
    assert str(parse_date("03-Dec-2026")) == "2026-12-03"
    assert parse_date("not a date") is None
    assert parse_domains("Hardware; Software") == ("Hardware", "Software")
    assert parse_domains("Other") == ("Other",) and parse_domains("") == ("Other",)
    assert parse_domains("Software; Unknown; Software") == ("Software",)
    assert quartiles([1, 2, 3, 4]) == (1.75, 2.5, 3.25)
    assert quartiles([]) is None


def test_parse_award_csv_rows_invalid_rows_and_duplicates():
    csv = (
        HEADER
        + '1350362,Supply of computer and accessories,Procurement Unit,OTM,Dhaka,2026-12-03,M/S. SYNERGY TRADING,800000.0,Hardware,Ministry A\n'
        + '1350362,Supply of computer and accessories,Procurement Unit,OTM,Dhaka,2026-12-03,Synergy Trading,800000.0,Hardware,Ministry A\n'
        + '12,Bad id,PE,RFQ,Dhaka,2026-12-03,Someone,1.0,Other,M\n'
        + '1380487.0,Repair permanent seed bed,Horticulture center,RFQL,Kishoreganj,2026-12-03,M/s Friends Enterprise,150000.0,Other,Ministry B\n'
        + '1380488,,PE,RFQ,Dhaka,2026-12-03,Someone,1.0,Other,M\n'
    )
    parsed = parse_award_csv(csv.encode())
    assert [r.egp_tender_id for r in parsed.rows] == ["1350362", "1380487"]
    assert parsed.duplicates_in_file == 1  # same tender, winner (normalised), value and date
    assert [line for line, _ in parsed.invalid] == [4, 6]
    first = parsed.rows[0]
    assert first.winner_key == "synergy trading" and first.value_bdt == 800000.0 and first.domains == ("Hardware",)
    assert first.procurement_method == "OTM" and str(first.signing_date) == "2026-12-03"


def test_missing_required_columns_are_reported():
    with pytest.raises(ValueError, match="awarded_to"):
        parse_award_csv(b"tender_id,title\n1350362,Something\n")
