"""Chatbot language understanding: normalisation, cue rules, entities and the intent model."""

import json

import numpy as np
import pytest
from sklearn.model_selection import StratifiedKFold, cross_val_score

from app.chat.cues import cue_intent, tender_ids
from app.chat.entities import extract
from app.chat.intent_model import FALLBACK, INTENTS_PATH, build_pipeline, default_model, load_examples, normalize


def test_normalize_keeps_bangla_vowel_signs_and_masks_numbers():
    assert normalize("সাহায্য দরকার! ১৩৭৬৩৩১ এর ডেডলাইন কবে?") == "সাহায্য দরকার 0 এর ডেডলাইন কবে"
    assert normalize("1376331 er DEADLINE kobe??") == "0 er deadline kobe"


def test_cue_rules_need_an_id_and_prefer_requirements():
    assert cue_intent("1376331 er deadline kobe") == "tender_deadline"
    assert cue_intent("১৩৭৬৩৩১ এর শেষ তারিখ কবে") == "tender_deadline"
    assert cue_intent("eligibility criteria ki 1376331 er") == "required_documents"
    assert cue_intent("1376331 e ami eligible?") == "my_eligibility"
    assert cue_intent("deadline kobe") is None  # no tender ID -> the model decides
    assert tender_ids("tender ১৩৭৬৩৩১ and 1367183") == ["1376331", "1367183"]


def test_entities():
    e = extract("software er open tender dekhao")
    assert e.domain == "Software" and e.search_term is None and not e.bangla
    e = extract("ওষুধের টেন্ডার দেখাও")
    assert e.domain == "Pharmaceuticals & Medical Supplies" and e.bangla
    assert extract("dhaka wasa er tender dekhao").search_term == "dhaka wasa"
    assert extract("find tenders about laptop").search_term == "laptop"
    assert extract("ei shoptahe kon tender sesh hobe").days == 7
    assert extract("আজকে কয়টা নতুন টেন্ডার").days == 0
    assert extract("tenders closing in 3 days").days == 3


def test_examples_file_is_balanced_enough():
    data = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))["intents"]
    assert len(data) == 22
    assert min(len(v) for v in data.values()) >= 30
    assert all(len(set(v)) == len(v) for v in data.values())


def test_cross_validated_accuracy_does_not_regress():
    texts, labels = load_examples()
    scores = cross_val_score(build_pipeline(), texts, np.array(labels), cv=StratifiedKFold(5, shuffle=True, random_state=42))
    # 0.809 on 23 Nov 2026 (16 intents); 0.789 on 6 Dec (17 intents); 0.793 on 6 Dec after adding 5 intents (22) and tuning features.
    assert scores.mean() >= 0.77


@pytest.mark.parametrize(
    ("message", "intent"),
    [
        ("Software er open tender dekhao", "search_tenders"),
        ("Ajke koto notun tender asche?", "new_tenders"),
        ("Ei shoptahe kon tender sesh hobe?", "closing_soon"),
        ("Kivabe apply korbo?", "how_to_apply"),
        ("আমার সেভ করা টেন্ডারগুলো দেখাও", "my_tracked"),
        ("1376331 er deadline kobe?", "tender_deadline"),
        ("Koto gula review baki?", "admin_pending_reviews"),
        ("hello", "greeting"),
        ("Who usually wins software tenders?", "market_winners"),
        ("Which tenders should I bid for?", "recommend_tenders"),
        ("Is my company verified?", "verification"),
        ("What is left in my bid checklist for 1362757?", "bid_checklist"),
        ("Why is the eligibility check not available?", "eligibility_help"),
        ("I forgot my password", "account_help"),
        ("How many companies are waiting for verification?", "verification"),
        ("oita kobe close hobe?", "tender_deadline"),
    ],
)
def test_suggested_questions_are_understood(message, intent):
    prediction = default_model().predict(message)
    assert prediction.understood and prediction.intent == intent


def test_off_topic_and_empty_messages_are_not_answered():
    model = default_model()
    assert model.predict("tell me a joke").intent == FALLBACK
    assert model.predict("   ").intent == FALLBACK
