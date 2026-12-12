"""High-precision cue rules applied before the intent model.

When a message contains a tender ID together with an unambiguous cue word, the intent is
certain and the model is not asked (e.g. "1376331 er deadline kobe" is always a deadline
question). Everything else goes to the model. Cues are matched on the normalised text.
"""

from __future__ import annotations

import re

_ID = re.compile(r"(?<!\d)\d{3,9}(?!\d)")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# Checked in this order: the first group with a hit wins. Requirement words come first because
# "eligibility criteria" / "যোগ্যতার শর্ত" ask about requirements, not about the company's result.
CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("required_documents", ("document", "requirement", "shorto", "শর্ত", "কাগজ", "kagoj", "ডকুমেন্ট", "experience", "অভিজ্ঞতা", "turnover", "টার্নওভার", "licen", "license", "certificate", "সার্টিফিকেট", "liquid", "criteria", "condition", "ki ki lagbe", "কী কী লাগবে")),
    ("my_eligibility", ("eligib", "qualify", "qualified", "joggo", "যোগ্য", "এলিজিবল", "bid korte", "বিড", "match result", "relevant naki", "relevant for")),
    ("tender_deadline", ("deadline", "dedline", "ডেডলাইন", "last date", "closing", "close", "kobe sesh", "sesh hobe", "shesh", "শেষ", "বন্ধ হবে", "koy din", "koto din", "কয়দিন", "days left", "still open", "ekhono open", "এখনো খোলা", "submit korte hobe kobe", "kobe porjonto")),
)


def tender_ids(text: str | None) -> list[str]:
    return _ID.findall(str(text or "").translate(_BN_DIGITS))


def cue_intent(text: str | None) -> str | None:
    raw = str(text or "")
    if not tender_ids(raw):
        return None
    lowered = raw.translate(_BN_DIGITS).lower()
    for intent, words in CUES:
        if any(w in lowered for w in words):
            return intent
    return None


# Keyword cues that need no tender ID: words that only ever appear in one kind of question.
# "verification code" is an account question, so account words are checked before verification words.
KEYWORD_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("account_help", ("password", "পাসওয়ার্ড", "otp", "ওটিপি", "verification code", "ভেরিফিকেশন কোড", "reset code", "code ashe", "code ase", "কোড আস", "verify my email", "verify email", "email verify", "email verification", "ইমেইল ভেরিফাই", "ইমেইল যাচাই")),
    ("bid_checklist", ("checklist", "চেকলিস্ট", "check list", "bid preparation", "bid prostuti", "বিড প্রস্তুতি")),
    ("verification", ("verified", "verify", "verification", "যাচাই", "ভেরিফাই", "unverified")),
    ("recommend_tenders", ("recommend", "suggest", "সাজেস্ট", "রেকমেন্ড", "সুপারিশ")),
)


def keyword_intent(text: str | None) -> str | None:
    lowered = str(text or "").lower()
    for intent, words in KEYWORD_CUES:
        if any(w in lowered for w in words):
            return intent
    return None
