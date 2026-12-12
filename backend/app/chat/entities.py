"""Entities in chat messages: tender IDs, domains, time windows and a free-text search term (pure Python)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.constants import DOMAINS

from .cues import tender_ids

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BANGLA = re.compile(r"[ঀ-৿]")

#: Words that point to a domain, in English, Banglish and Bangla. Matched as whole words / phrases.
DOMAIN_WORDS: dict[str, tuple[str, ...]] = {
    "Software": ("software", "softwer", "সফটওয়্যার"),
    "IT Services": ("it services", "it service", "it support", "আইটি সার্ভিস", "আইটি"),
    "Hardware": ("hardware", "হার্ডওয়্যার"),
    "Construction & Civil Works": ("construction", "civil works", "civil", "nirman", "নির্মাণ"),
    "Electrical & Power Equipment": ("electrical", "power equipment", "ইলেকট্রিক্যাল", "বৈদ্যুতিক"),
    "Medical Equipment": ("medical equipment", "hospital equipment", "চিকিৎসা সরঞ্জাম"),
    "Pharmaceuticals & Medical Supplies": ("pharmaceutical", "pharma", "medicine", "oshudh", "osudh", "ওষুধ"),
    "Office Equipment & Furniture": ("office equipment", "furniture", "আসবাব", "ফার্নিচার"),
    "Vehicles & Transportation": ("vehicle", "vehicles", "transport", "gari", "গাড়ি"),
    "Industrial Machinery": ("industrial machinery", "machinery", "যন্ত্রপাতি"),
    "Food & Dietary Supplies": ("food", "dietary", "khabar", "khadyo", "খাদ্য", "খাবার"),
    "Agriculture & Livestock": ("agriculture", "agricultural", "livestock", "krishi", "কৃষি", "প্রাণিসম্পদ"),
    "Water Supply & Sanitation": ("water supply", "sanitation", "pani", "পানি সরবরাহ", "স্যানিটেশন"),
    "Laboratory & Scientific Equipment": ("laboratory", "lab equipment", "scientific", "ল্যাব", "ল্যাবরেটরি"),
    "Cleaning, Laundry & Facility Services": ("cleaning", "laundry", "facility services", "porishkar", "পরিষ্কার", "লন্ড্রি"),
    "Consultancy & Professional Services": ("consultancy", "consultant", "consulting", "poramorshok", "পরামর্শক"),
    "Education, Training & Sports": ("education", "training", "sports", "shikkha", "khela", "শিক্ষা", "খেলাধুলা"),
    "Clothing, Uniforms & Textiles": ("clothing", "uniform", "textile", "kapor", "পোশাক", "ইউনিফর্ম"),
    "Printing & Publications": ("printing", "publication", "chapa", "ছাপা", "মুদ্রণ"),
}
# Item words (laptop, printer, road, ...) are not domains: they are used as a title search instead.
assert set(DOMAIN_WORDS) == set(DOMAINS)

#: Days ahead / back for time words. First match wins (longer phrases first).
_TIME_WORDS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("this month", "ei mashe", "এই মাসে", "এই মাস", "30 days", "30 din"), 30),
    (("this week", "ei shoptahe", "ei week", "এই সপ্তাহে", "এই সপ্তাহ", "7 din", "7 days", "next week"), 7),
    (("tomorrow", "kalke", "kal ", "আগামীকাল", "কালকে", "কাল "), 1),
    (("today", "ajke", "aj ", "ajker", "আজকে", "আজ", "আজকের"), 0),
)
_N_DAYS = re.compile(r"(\d{1,2})\s*(?:days?|din|diner|দিন)")

# Words removed before using the rest of a message as a search term.
_STOP = set(
    """show find search list give me any all the of for from by in on to a an is are which what tenders tender open
    please about dekhao dekhan khujo khuje dao er ar ache ase kono kon gula gulo naki related kenar kajer
    দেখাও খুঁজে দাও এর আছে কোনো কোন গুলো টেন্ডার টেন্ডারগুলো খোলা টেন্ডারের""".split()
)


@dataclass(frozen=True, slots=True)
class Entities:
    tender_ids: tuple[str, ...]
    domain: str | None
    days: int | None
    search_term: str | None
    bangla: bool


def _has(text: str, phrase: str) -> bool:
    if _BANGLA.search(phrase):  # Bangla words take suffixes; a substring match is enough
        return phrase.strip() in text
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase.strip())}(?![a-z0-9])", text) is not None


def find_domain(text: str) -> str | None:
    lowered = text.lower()
    for domain, words in DOMAIN_WORDS.items():
        if any(_has(lowered, w) for w in words):
            return domain
    return None


def find_days(text: str) -> int | None:
    lowered = f" {text.translate(_BN_DIGITS).lower()} "
    m = _N_DAYS.search(lowered)
    if m:
        return min(int(m.group(1)), 90)
    for words, days in _TIME_WORDS:
        if any(w in lowered for w in words):
            return days
    return None


def search_term(text: str, domain: str | None) -> str | None:
    """Leftover words that may name an organisation or item, e.g. 'dhaka wasa' in 'dhaka wasa er tender dekhao'."""
    if domain is not None:
        return None
    words = [w for w in re.findall(r"[\wঀ-৿]+", text.lower()) if w not in _STOP and not w.isdigit() and len(w) > 1]
    term = " ".join(words).strip()
    return term or None


def extract(message: str) -> Entities:
    text = str(message or "")
    domain = find_domain(text)
    return Entities(
        tender_ids=tuple(dict.fromkeys(tender_ids(text))),
        domain=domain,
        days=find_days(text),
        search_term=search_term(text, domain),
        bangla=_BANGLA.search(text) is not None,
    )
