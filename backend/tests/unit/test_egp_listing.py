"""Parser for e-GP search result rows. Fixture rows are copied from real portal responses
saved in the research notebook (cells 7 and 236)."""

from datetime import datetime

from app.scraping.egp_listing import parse_listing

ROW_LIVE = (
    "<tr class='bgColor-white'><td class=\"t-align-center\">1</td><td class=\"t-align-center\">1367183,<br/>BKB/HO/ICT-OP/7(5)-101/2026-2027/498,<br/>"
    "<label style=\"color: red;font-weight: bold;\">Live</label></td><td class=\"t-align-left\">Goods,<br /><form name=\"viewtenderform_0\" id=\"viewtenderform_0\" "
    "method=\"POST\" action=\"/resources/common/ViewTender.jsp\" target=\"_blank\"><input type=\"hidden\" name=\"id\" value=\"1367183\" />"
    "<input type=\"hidden\" name=\"h\" value=\"t\" /><a onclick=\"document.getElementById('viewtenderform_0').submit();\" href='javascript:void(0);'>"
    "<span id='tenderBrief_0'><p>Expected Credit Loss (ECL) Software based solution including related consultancy services.&nbsp;</p>\n</span></a></form></td>"
    "<td class=\"t-align-left\">Ministry of Finance,<br/> Financial Institutions Division,<br/> Bangladesh Krishi Bank,<br/> ICT Operation Department</td>"
    "<td class=\"t-align-center\">NCT,<br /> OTM</td><td class=\"t-align-center\">09-Nov-2026 16:00,<br />25-Nov-2026 16:00</td></tr>"
)
ROW_PROCESSED = (
    "<tr class='bgColor-Green'><td class=\"t-align-center\">2</td><td class=\"t-align-center\">215386,<br/>HARA/POUR/NOBIDEP/2018/556,<br/>"
    "<span style=\"color: red;font-weight: bold;\">Being processed</span></td><td class=\"t-align-left\">Works,<br /><form name=\"viewtenderform_1\">"
    "<input type=\"hidden\" name=\"id\" value=\"215386\" /><a href='javascript:void(0);'><span id='tenderBrief_1'><p>Package No-WNOBI-HaragRang-P/lll/(1)<br />\n"
    "a Improvement of road from Poddarpara main road &amp; link road</p>\n</span></a></form></td>"
    "<td class=\"t-align-left\">Ministry of Local Government, Rural Development and Co-operatives,<br/> Local Government Division</td>"
    "<td class=\"t-align-center\">NCT,<br /> OTM</td><td class=\"t-align-center\">01-Aug-2018 12:00,<br />20-Aug-2018 14:00</td></tr>"
)


def test_real_rows_are_parsed():
    parsed = parse_listing(ROW_LIVE + ROW_PROCESSED)
    assert parsed.skipped == []
    first, second = parsed.rows
    assert first.egp_tender_id == "1367183"
    assert first.reference_no == "BKB/HO/ICT-OP/7(5)-101/2026-2027/498"
    assert first.portal_status == "Live"
    assert first.tender_nature == "Goods"
    assert first.title == "Expected Credit Loss (ECL) Software based solution including related consultancy services."
    assert first.organization == "Ministry of Finance, Financial Institutions Division, Bangladesh Krishi Bank, ICT Operation Department"
    assert first.procurement_method == "NCT, OTM"
    # 09-Nov-2026 16:00 in Dhaka (UTC+6) is stored as naive UTC
    assert first.published_at == datetime(2026, 11, 9, 10, 0)
    assert first.closing_at == datetime(2026, 11, 25, 10, 0)
    assert second.egp_tender_id == "215386"
    assert second.portal_status == "Being processed"
    assert second.tender_nature == "Works"
    assert second.title == "Package No-WNOBI-HaragRang-P/lll/(1) a Improvement of road from Poddarpara main road & link road"


def test_raw_values_and_hash_are_stable():
    row = parse_listing(ROW_LIVE).rows[0]
    assert row.raw()["publication_date"] == "09-Nov-2026 16:00"
    assert row.raw()["portal_status"] == "Live"
    assert row.row_hash == parse_listing(ROW_LIVE).rows[0].row_hash
    changed = parse_listing(ROW_LIVE.replace(">Live<", ">Contract Awarded<")).rows[0]
    assert changed.row_hash != row.row_hash  # a status change is new provenance


def test_unreadable_rows_are_reported_not_dropped():
    no_id = ROW_LIVE.replace("1367183,", "n/a,").replace('value="1367183"', 'value=""')
    bad_date = ROW_PROCESSED.replace("01-Aug-2018 12:00", "soon")
    parsed = parse_listing(no_id + bad_date)
    assert parsed.rows == []
    assert [s.reason for s in parsed.skipped] == ["no tender ID", "publication or closing date not readable"]
    assert [s.position for s in parsed.skipped] == [1, 2]


def test_empty_and_header_only_responses():
    assert parse_listing("").is_empty
    header = "<tr><th>No.</th><th>ID</th></tr>"
    assert parse_listing(header).is_empty


def test_unclosed_rows_are_still_read():
    parsed = parse_listing(ROW_LIVE.replace("</tr>", "") + ROW_PROCESSED)
    assert [r.egp_tender_id for r in parsed.rows] == ["1367183", "215386"]
