"""Process-wide access to the domain classifier and helpers to store model labels."""

from __future__ import annotations

import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.domain.constants import DomainSource
from app.ml.predictor import DomainClassifier, ModelStatus
from app.models import Tender, TenderDomain

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_state: tuple[DomainClassifier | None, ModelStatus] | None = None


def get_classifier(reload: bool = False) -> tuple[DomainClassifier | None, ModelStatus]:
    """Load once (thread-safe). Returns (None, status) when the model is unavailable."""
    global _state  # noqa: PLW0603 - module-level cache
    with _lock:
        if _state is None or reload:
            s = get_settings()
            _state = DomainClassifier.load(s.ml_model_path, s.ml_model_sha256, s.ml_labels_path, s.ml_allow_sklearn_version_mismatch)
            if _state[0] is not None:
                logger.info("domain model loaded", extra={"sklearn": _state[1].sklearn_runtime})
        return _state


def set_classifier_for_tests(classifier: DomainClassifier | None, status: ModelStatus) -> None:
    global _state  # noqa: PLW0603
    _state = (classifier, status)


def add_model_labels(db: Session, tenders: list[Tender], classifier: DomainClassifier, batch_size: int = 500) -> int:
    """Store model suggestions (source='model', score=decision margin) for tenders that have none."""
    added = 0
    for i in range(0, len(tenders), batch_size):
        chunk = tenders[i : i + batch_size]
        ids = [t.id for t in chunk]
        already = set(db.scalars(select(TenderDomain.tender_id).where(TenderDomain.tender_id.in_(ids), TenderDomain.source == DomainSource.MODEL.value)))
        todo = [t for t in chunk if t.id not in already]
        if not todo:
            continue
        predictions = classifier.predict_many([t.canonical_title for t in todo])
        for tender, pred in zip(todo, predictions, strict=True):
            for score in pred.predicted:
                db.add(TenderDomain(tender_id=tender.id, domain=score.domain, source=DomainSource.MODEL.value, score=score.margin))
                added += 1
    return added
