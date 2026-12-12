from datetime import datetime
from decimal import Decimal

from app.domain.amounts import find_amount
from app.domain.dates import parse_egp_datetime, to_iso_utc
from app.domain.matching import format_bdt
from app.domain.text import clean_title, normalize_procurement_method, split_portal_category


def test_clean_title_matches_notebook_rule():
    assert clean_title("EED/DM/Revenue/Govt.Repair  WR-153 Re-Construction (FY-2025-26)") == ("eed dm revenue govt repair wr 153 re construction fy 2025 26")
    assert clean_title(None) == ""
    assert clean_title("   ***  ") == ""


def test_procurement_method_normalisation():
    assert normalize_procurement_method("NCT, OTM") == "NCT, OTM"
    assert normalize_procurement_method("NCT OTM") == "NCT, OTM"
    assert normalize_procurement_method(" NCT  OSTETM ") == "NCT, OSTETM"


def test_split_portal_category():
    assert split_portal_category("Software - Goods") == ("Software", "Goods")
    assert split_portal_category("Vehicles & Transportation - Physical Services") == ("Vehicles & Transportation", "Physical Services")


def test_egp_dates_are_dhaka_time_stored_as_utc():
    # 20:00 in Dhaka (UTC+6) is 14:00 UTC; trailing comma from the scraper is tolerated.
    assert parse_egp_datetime("09-Nov-2026 20:00,") == datetime(2026, 11, 9, 14, 0)
    assert parse_egp_datetime("25-Nov-2026 13:00") == datetime(2026, 11, 25, 7, 0)
    assert parse_egp_datetime("not a date") is None
    assert parse_egp_datetime("") is None
    assert to_iso_utc(datetime(2026, 11, 9, 14, 0)) == "2026-11-09T14:00:00Z"


def test_amount_parsing_in_bangladeshi_units():
    assert find_amount("turnover of Tk. 2.00 crore in the last 3 years") == Decimal("20000000.00")
    assert find_amount("value not less than Tk.50.00 lac") == Decimal("5000000.00")
    assert find_amount("BDT 5,000,000 only") == Decimal("5000000")
    assert find_amount("Taka 1.5 million") == Decimal("1500000.0")
    assert find_amount("10 lakh taka") == Decimal("1000000")
    assert find_amount("no amount here") is None


def test_format_bdt_uses_lakh_crore_grouping():
    assert format_bdt(Decimal(20_000_000)) == "BDT 2,00,00,000"
    assert format_bdt(5_000_000) == "BDT 50,00,000"
    assert format_bdt(950) == "BDT 950"
