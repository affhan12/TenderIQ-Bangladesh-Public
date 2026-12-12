"""Prediction service for the released TenderIQ domain classification pipeline.

Facts taken from the training notebook and release files (not assumptions):

* Artifact: ``tenderiq_domain_classification_pipeline.pkl`` — a scikit-learn
  ``Pipeline([("tfidf", TfidfVectorizer(...)), ("classifier", OneVsRestClassifier(LinearSVC(...)))])``
  trained with scikit-learn 1.6.1 on **tender titles** cleaned by ``clean_title``.
* Output: 10 binary labels in the order of ``domain_labels.json``.
* Labels are collection labels (the domain whose keyword search returned the tender),
  not independent document review, so reported F1 scores describe agreement with them.

LinearSVC has no calibrated probabilities. This service reports the raw decision
margin (signed distance to each one-vs-rest hyperplane) and never calls it a probability.
A label is predicted when its margin is > 0, which is exactly ``pipeline.predict``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.domain.constants import MODEL_DOMAINS
from app.domain.text import clean_title

logger = logging.getLogger(__name__)

TRAINED_SKLEARN_VERSION = "1.6.1"
MAX_INPUT_CHARS = 5000


class ModelUnavailableError(RuntimeError):
    """Raised when the model is not installed, fails its integrity check or cannot be loaded."""


class EmptyInputError(ValueError):
    """Raised when the input has no usable characters after cleaning."""


@dataclass(slots=True, frozen=True)
class DomainScore:
    domain: str
    margin: float


@dataclass(slots=True)
class Prediction:
    cleaned_text: str
    predicted: list[DomainScore]
    margins: list[DomainScore]
    used_description: bool

    @property
    def top_candidate(self) -> DomainScore:
        return max(self.margins, key=lambda d: d.margin)


@dataclass(slots=True)
class ModelStatus:
    loaded: bool
    model_path: str
    sha256_expected: str | None
    sha256_actual: str | None = None
    sklearn_runtime: str | None = None
    sklearn_trained: str = TRAINED_SKLEARN_VERSION
    labels: list[str] = field(default_factory=list)
    error: str | None = None


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class DomainClassifier:
    """Loads the trusted pipeline once and serves predictions."""

    def __init__(self, pipeline: Any, labels: list[str]) -> None:
        self._pipeline = pipeline
        self.labels = labels

    @classmethod
    def load(
        cls,
        model_path: str | Path,
        expected_sha256: str | None,
        labels_path: str | Path | None = None,
        allow_version_mismatch: bool = False,
    ) -> tuple[DomainClassifier | None, ModelStatus]:
        """Verify and load the model. Never raises; returns (classifier or None, status)."""
        path = Path(model_path)
        status = ModelStatus(loaded=False, model_path=str(path), sha256_expected=expected_sha256)
        try:
            import sklearn

            status.sklearn_runtime = sklearn.__version__
            if not path.is_file():
                raise ModelUnavailableError(f"Model file not found at {path}")
            actual = sha256_of(path)
            status.sha256_actual = actual
            if not expected_sha256:
                raise ModelUnavailableError("ML_MODEL_SHA256 is not configured; refusing to unpickle an unverified file.")
            if actual.lower() != expected_sha256.lower():
                raise ModelUnavailableError("Model file SHA-256 does not match ML_MODEL_SHA256; refusing to load it.")
            if sklearn.__version__ != TRAINED_SKLEARN_VERSION and not allow_version_mismatch:
                raise ModelUnavailableError(
                    f"scikit-learn {sklearn.__version__} is installed but the model was trained with {TRAINED_SKLEARN_VERSION}. Install scikit-learn==1.6.1 (see requirements.txt)."
                )
            labels = list(MODEL_DOMAINS)
            if labels_path and Path(labels_path).is_file():
                labels = json.loads(Path(labels_path).read_text(encoding="utf-8"))
            if labels != list(MODEL_DOMAINS):
                raise ModelUnavailableError("domain_labels.json does not match the 10 TenderIQ domains in the expected order.")

            import joblib

            # joblib.load unpickles: only ever called after the SHA-256 check above.
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                pipeline = joblib.load(path)
            for w in caught:
                logger.warning("model load warning: %s", w.message)

            steps = dict(getattr(pipeline, "named_steps", {}))
            if set(steps) != {"tfidf", "classifier"} or not hasattr(steps["classifier"], "decision_function"):
                raise ModelUnavailableError("Unexpected model structure; expected Pipeline(tfidf, classifier) with decision_function.")
            n_out = len(getattr(steps["classifier"], "estimators_", []))
            if n_out != len(labels):
                raise ModelUnavailableError(f"Model has {n_out} outputs but {len(labels)} labels were provided.")
            status.loaded = True
            status.labels = labels
            return cls(pipeline, labels), status
        except ModelUnavailableError as exc:
            status.error = str(exc)
        except Exception as exc:
            status.error = f"Could not load model: {exc.__class__.__name__}: {exc}"
        logger.warning("domain model unavailable: %s", status.error)
        return None, status

    def predict(self, title: str, description: str | None = None) -> Prediction:
        """Predict domains for one tender.

        The model was trained on titles only. A description, when given, is appended
        to the title before cleaning; such predictions are outside the training
        distribution and are flagged with ``used_description``.
        """
        raw = (title or "")[:MAX_INPUT_CHARS]
        used_description = bool(description and description.strip())
        if used_description:
            raw = f"{raw} {(description or '')[:MAX_INPUT_CHARS]}"
        cleaned = clean_title(raw)
        if not cleaned:
            raise EmptyInputError("Text has no letters or digits after cleaning.")
        return self.predict_many([cleaned], already_clean=True, used_description=used_description)[0]

    def predict_many(self, texts: list[str], already_clean: bool = False, used_description: bool = False) -> list[Prediction]:
        cleaned = texts if already_clean else [clean_title(t) for t in texts]
        margins = self._pipeline.decision_function(cleaned)
        results: list[Prediction] = []
        for text, row in zip(cleaned, margins, strict=True):
            scores = [DomainScore(label, round(float(m), 4)) for label, m in zip(self.labels, row, strict=True)]
            predicted = sorted((s for s in scores if s.margin > 0), key=lambda s: s.margin, reverse=True)
            results.append(Prediction(cleaned_text=text, predicted=predicted, margins=scores, used_description=used_description))
        return results
