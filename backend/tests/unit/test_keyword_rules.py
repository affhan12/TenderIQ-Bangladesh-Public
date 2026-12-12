import json

import pytest

from app.domain.constants import DOMAINS, MODEL_DOMAINS, NEW_DOMAINS
from app.domain.keyword_rules import KEYWORDS_PATH, KeywordRules, default_rules


def test_keyword_file_covers_the_ten_notebook_domains_and_the_additions():
    data = json.loads(KEYWORDS_PATH.read_text(encoding="utf-8"))
    assert list(data["domains"]) == list(MODEL_DOMAINS)
    assert sum(len(v) for v in data["domains"].values()) == 295  # 5 x 34 + 5 x 25 keywords from the notebook, unchanged
    assert set(data["additions"]["domains"]) <= set(DOMAINS)
    rules = default_rules()
    assert rules.domains == DOMAINS
    assert set(NEW_DOMAINS) <= set(data["additions"]["domains"])  # every new domain has a keyword list
    assert rules.keyword_count() == 295 + 344 + 242  # plus the documented additions of 2026-11-23 (9), 2026-12-06 (335) and round 3 (242)


def test_additions_close_the_gaps_seen_in_the_first_scrape():
    rules = default_rules()
    assert [m.domain for m in rules.match("Repair & Renovation works of Building-03")] == ["Construction & Civil Works"]
    assert [m.domain for m in rules.match("Procurement of Non-EDCL Medicine")] == ["Pharmaceuticals & Medical Supplies"]
    assert [m.domain for m in rules.match("Procurement of Stationary F.Y 2026-2027")] == ["Office Equipment & Furniture"]
    # "Repair" alone is deliberately not a keyword
    assert rules.match("Repair of main gate") == []


def test_whole_word_case_insensitive_matching():
    rules = default_rules()
    matches = rules.match("Supply of Desktop Computer and LAPTOP for ICT division")
    assert [m.domain for m in matches] == ["Hardware"]
    assert {"Desktop Computer", "Laptop"} <= set(matches[0].keywords)
    # "Car" must not match inside "Cartridge"
    assert "Vehicles & Transportation" not in [m.domain for m in rules.match("Supply of toner cartridge")]


def test_several_domains_and_no_domain():
    rules = default_rules()
    domains = [m.domain for m in rules.match("Software development and IT support services")]
    assert domains == ["IT Services", "Software"]  # DOMAINS order
    assert [m.domain for m in rules.match("Purchase of fish feed")] == ["Agriculture & Livestock"]  # "fish" alone is not a food keyword
    assert rules.match("") == []


@pytest.mark.parametrize(
    ("title", "domain"),
    [
        ("Procurement of Dietary Articles (Different types of animal Protein) of Package-4", "Food & Dietary Supplies"),
        ("Soybean oil for the 3rd quarter from January-2027 to March-2027", "Food & Dietary Supplies"),
        ("Supply of F1 Hybrid Watermelon Seed (Winter Season) for Khulna Region", "Agriculture & Livestock"),
        ("Installation of 64 Nos Shallow Tubewell with 6 No. Hand Pump", "Water Supply & Sanitation"),
        ("Procurement of Laboratory Instruments for Water Quality Monitoring", "Laboratory & Scientific Equipment"),
        ("Procurement of Linen Washing for the F.Y 2026-27", "Cleaning, Laundry & Facility Services"),
        ("Engagement of Gender Specialist (Individual Consultant) for SICIP", "Consultancy & Professional Services"),
        ("Procurement of Sports Goods F.Y. 2026-27", "Education, Training & Sports"),
        ("Supply of clothing/Uniform", "Clothing, Uniforms & Textiles"),
        ("Procurement of Printing and Binding (2026-2027)", "Printing & Publications"),
        ("Improvement of Dhamore UP - Panchsiri hat Road from Ch.1000-3180", "Construction & Civil Works"),
        ("Repair with SBST work at Ch. 16+120 to 17+240", "Construction & Civil Works"),
        ("Annual scheduled repair and maintenance work for the 33kV Jangalia line", "Electrical & Power Equipment"),
        ("Procurement of Chemical Re-agent for the F.Y. 2026-2027", "Pharmaceuticals & Medical Supplies"),
    ],
)
def test_round_two_keywords_label_scraped_titles(title, domain):
    assert domain in [m.domain for m in default_rules().match(title)]


def test_domain_lists():
    assert DOMAINS == MODEL_DOMAINS + NEW_DOMAINS and len(MODEL_DOMAINS) == 10 and len(NEW_DOMAINS) == 9
    assert all(len(d) <= 64 for d in DOMAINS)  # tender_domains.domain and company_domains.domain are VARCHAR(64)


def test_unknown_domain_in_keyword_file_is_rejected():
    with pytest.raises(ValueError):
        KeywordRules({"Agriculture": ["seed"]})


def test_exclusions_cancel_a_keyword_only_in_its_context():
    rules = default_rules()
    feeder = "Maintenance work of 11 KV feeder Madarbari K-01 and other related necessary works for system development under BPDB"
    assert "Software" not in [m.domain for m in rules.match(feeder)]
    assert "Electrical & Power Equipment" in [m.domain for m in rules.match(feeder)]
    assert "Software" in [m.domain for m in rules.match("System Development of the online licensing MIS")]
    custom = KeywordRules({"Software": ["System Development"]}, {"Software": {"System Development": ["feeder"]}})
    assert custom.match("System development of feeder lines") == []
    assert [m.domain for m in custom.match("System development of HR portal")] == ["Software"]


@pytest.mark.parametrize(
    ("title", "domain"),
    [
        ("Reconstruction of Chomorpur Community Clinic (Type-A) at Sadullapur Union", "Construction & Civil Works"),
        ("Installation of Roof Top Solar System in Residential area", "Electrical & Power Equipment"),
        ("Procurement of 25 mm (DN 25) Domestic Water Meter for Dhaka WASA.", "Water Supply & Sanitation"),
        ("Defibrillator/AED with Neonatal Paddles with related Services", "Medical Equipment"),
        ("PROCUREMENT OF RAINCOAT [AGET GREEN]", "Clothing, Uniforms & Textiles"),
        ("Supply of office stationaries under DEE/CTG office.", "Office Equipment & Furniture"),
        ("Refit/Docking and repair of various defects of the Self-Sustained Pontoon", "Vehicles & Transportation"),
        ("Procurement of Servers", "Hardware"),
        ("Mobile Forensic Solution", "Software"),
    ],
)
def test_round_three_keywords_label_audited_titles(title, domain):
    assert domain in [m.domain for m in default_rules().match(title)]


def test_round_three_avoids_broad_words():
    rules = default_rules()
    assert "Construction & Civil Works" not in [m.domain for m in rules.match("Civil Aviation Authority annual report")]
    assert "Industrial Machinery" not in [m.domain for m in rules.match("Optimization Tools Upgradation System")]
