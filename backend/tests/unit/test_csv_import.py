import os
from pathlib import Path

import pytest

from app.domain.csv_import import parse_tender_csv

HEADER = "serial_no,tender_id,tender_title,organization,category,procurement_method,publication_date,closing_date,source_url\n"


def _csv(*rows: str) -> bytes:
    return (HEADER + "".join(r + "\n" for r in rows)).encode()


def test_valid_rows_are_grouped_by_tender_id_and_duplicates_preserved():
    content = _csv(
        '1,1367183,"ECL Software solution","Bangladesh Krishi Bank","Software - Goods","NCT, OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",https://x',
        '2,1367183,"ECL Software solution","Bangladesh Krishi Bank","IT Services - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",https://x',
        '3,1367183,"ECL software based solution","Bangladesh Krishi Bank","Software - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",https://x',
        '4,1369193,"LAN maintenance","Police HQ","IT Services - Services","NCT, OTM","10-Nov-2026 10:00,","20-Nov-2026 12:00",https://x',
    )
    parsed = parse_tender_csv(content, "t.csv")
    assert parsed.missing_columns == []
    assert parsed.total_rows == 4
    assert parsed.valid_rows == 4
    assert parsed.unique_tender_ids == 2
    assert parsed.duplicate_rows == 2
    group = parsed.groups["1367183"]
    assert group.portal_domains == ["Software", "IT Services"]
    assert group.has_title_conflict and parsed.title_conflicts == 1
    assert group.canonical.title == "ECL Software solution"
    assert group.canonical.procurement_method == "NCT, OTM"
    assert len({r.row_hash for r in group.rows}) == 3
    assert parsed.can_import


def test_invalid_rows_are_reported_not_dropped_silently():
    content = _csv(
        '1,12,"Short id","Org","Software - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",u',
        '2,1000001,"","Org","Software - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",u',
        '3,1000002,"Title","Org","Gardening - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",u',
        '4,1000003,"Title","Org","Software - Goods","NCT OTM","2026/11/09","25-Nov-2026 13:00",u',
        '5,1000004,"Title","Org","Software - Goods","NCT OTM","25-Nov-2026 16:00,","09-Nov-2026 13:00",u',
        '6,1000005,"Good","Org","Software - Goods","NCT OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",u',
    )
    parsed = parse_tender_csv(content, "t.csv")
    reasons = [r.reason for r in parsed.invalid_rows]
    assert [r.row_number for r in parsed.invalid_rows] == [2, 3, 4, 5, 6]
    assert "tender_id" in reasons[0] and "tender_title" in reasons[1] and "category" in reasons[2]
    assert "publication_date" in reasons[3] and "before" in reasons[4]
    assert parsed.valid_rows == 1


def test_missing_columns_block_import():
    parsed = parse_tender_csv(b"a,b\n1,2\n", "bad.csv")
    assert set(parsed.missing_columns) >= {"tender_id", "tender_title", "closing_date"}
    assert not parsed.can_import


DATASET = Path(os.environ.get("TENDERIQ_DATASET_CSV", "../data/tender_list_bangladesh.csv"))


@pytest.mark.skipif(not DATASET.exists(), reason="real dataset not available on this machine")
def test_real_dataset_parses_with_expected_counts():
    parsed = parse_tender_csv(DATASET.read_bytes(), DATASET.name)
    assert parsed.total_rows == 11117
    assert parsed.unique_tender_ids + len({r.row_number for r in parsed.invalid_rows}) >= 10582
    assert parsed.valid_rows + len(parsed.invalid_rows) == 11117
    assert parsed.title_conflicts > 0


@pytest.mark.parametrize(("tender_id", "valid"), [("12", False), ("676", True), ("1400001", True), ("123456789", True), ("1234567890", False), ("14OO001", False), ("", False)])
def test_tender_id_rule_accepts_3_to_9_digits(tender_id, valid):
    # 3-digit IDs are valid: the real dataset contains tender 676.
    row = f'1,{tender_id},"Some title","Org","Software - Goods","NCT, OTM","09-Nov-2026 16:00,","25-Nov-2026 13:00",u'
    parsed = parse_tender_csv(_csv(row), "t.csv")
    assert (parsed.valid_rows == 1) is valid
