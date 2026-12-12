"""Intent classifier for chat messages in English, Banglish and Bangla (no LLM, no external API).

Character n-grams (1-4, within word boundaries) plus word unigrams -> TF-IDF -> LinearSVC.
Character n-grams tolerate Banglish spelling variants ("deadline", "dedline", "kobe", "kbe").
Numbers (tender IDs, Bangla digits included) are replaced by a placeholder so the model learns
the shape of a question, not particular IDs.

The model is trained from ``intents.json`` when first used (about a second); nothing is pickled,
so the examples file is the single source. A message is answered only when the top decision margin
is at least ``threshold``; otherwise the bot says it did not understand. Messages with a tender ID
and an unambiguous cue word are decided by ``cues.py`` before the model.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from .cues import cue_intent, keyword_intent

INTENTS_PATH = Path(__file__).with_name("intents.json")
FALLBACK = "unknown"
DEFAULT_THRESHOLD = -0.3
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUMBER = re.compile(r"\d+")
_SPACES = re.compile(r"\s+")
# Keep letters, digits and the whole Bengali block: Bangla vowel signs (া ি ্ …) are combining marks, not \w.
_PUNCT = re.compile(r"[^\w\s\u0980-\u09FF]")
_TOKEN = r"[\w\u0980-\u09FF]+"


def normalize(text: str | None) -> str:
    value = str(text or "").translate(_BN_DIGITS).lower()
    value = _NUMBER.sub(" 0 ", value)
    value = _PUNCT.sub(" ", value)
    return _SPACES.sub(" ", value).strip()


@dataclass(frozen=True, slots=True)
class IntentPrediction:
    intent: str
    margin: float
    understood: bool
    alternatives: tuple[str, ...]


def build_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True, min_df=1)),
            # Word unigrams: bigrams added noise once the 22 intents shared many phrases (5-fold CV 0.766 -> 0.787).
            ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 1), sublinear_tf=True, token_pattern=_TOKEN)),
        ]
    )
    return Pipeline([("features", features), ("clf", LinearSVC(C=1.0, class_weight="balanced", random_state=42))])


def load_examples(path: Path = INTENTS_PATH) -> tuple[list[str], list[str]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    texts, labels = [], []
    for intent, examples in data["intents"].items():
        for example in examples:
            texts.append(normalize(example))
            labels.append(intent)
    return texts, labels


class IntentModel:
    def __init__(self, pipeline: Pipeline, threshold: float = DEFAULT_THRESHOLD) -> None:
        self._pipeline = pipeline
        self.threshold = threshold

    @classmethod
    def train(cls, path: Path = INTENTS_PATH, threshold: float = DEFAULT_THRESHOLD) -> IntentModel:
        texts, labels = load_examples(path)
        return cls(build_pipeline().fit(texts, labels), threshold)

    @property
    def intents(self) -> tuple[str, ...]:
        return tuple(self._pipeline.classes_)

    def predict(self, message: str) -> IntentPrediction:
        text = normalize(message)
        if not text:
            return IntentPrediction(FALLBACK, float("-inf"), False, ())
        cued = cue_intent(message) or keyword_intent(message)
        if cued is not None:
            return IntentPrediction(cued, 1.0, True, ())
        scores = self._pipeline.decision_function([text])[0]
        order = np.argsort(scores)[::-1]
        best = self._pipeline.classes_[order[0]]
        margin = float(scores[order[0]])
        understood = margin >= self.threshold and best != "out_of_scope"
        alternatives = tuple(str(self._pipeline.classes_[i]) for i in order[1:3])
        return IntentPrediction(str(best) if understood else FALLBACK, margin, understood, alternatives)


@lru_cache(maxsize=1)
def default_model() -> IntentModel:
    return IntentModel.train()
