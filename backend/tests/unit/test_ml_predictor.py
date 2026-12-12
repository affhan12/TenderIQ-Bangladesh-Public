"""Tests for the domain classifier service.

They use the real released model when ML_MODEL_PATH points to it; otherwise they skip.
Set ML_MODEL_SHA256 to the release hash (see .env.example).
"""

import os
from pathlib import Path

import pytest

from app.ml.predictor import DomainClassifier, EmptyInputError

MODEL = Path(os.environ.get("ML_MODEL_PATH", "ml_models/tenderiq_domain_classification_pipeline.pkl"))
SHA = os.environ.get("ML_MODEL_SHA256", "88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69")
ALLOW_MISMATCH = os.environ.get("ML_ALLOW_SKLEARN_VERSION_MISMATCH", "false").lower() == "true"


def test_missing_file_is_reported_not_raised(tmp_path):
    clf, status = DomainClassifier.load(tmp_path / "nope.pkl", SHA)
    assert clf is None and not status.loaded and "not found" in (status.error or "")


def test_hash_mismatch_refuses_to_unpickle(tmp_path):
    fake = tmp_path / "model.pkl"
    fake.write_bytes(b"not a pickle")
    clf, status = DomainClassifier.load(fake, SHA)
    assert clf is None and "SHA-256" in (status.error or "")


def test_unconfigured_hash_refuses(tmp_path):
    fake = tmp_path / "model.pkl"
    fake.write_bytes(b"x")
    clf, status = DomainClassifier.load(fake, None)
    assert clf is None and "ML_MODEL_SHA256" in (status.error or "")


@pytest.fixture(scope="module")
def classifier():
    if not MODEL.is_file():
        pytest.skip("released model file not installed")
    clf, status = DomainClassifier.load(MODEL, SHA, MODEL.with_name("domain_labels.json"), allow_version_mismatch=ALLOW_MISMATCH)
    if clf is None:
        pytest.skip(f"model unavailable: {status.error}")
    return clf


def test_predicts_software_for_software_title(classifier):
    pred = classifier.predict("Expected Credit Loss (ECL) Software based solution including related consultancy services.")
    names = [d.domain for d in pred.predicted]
    assert "Software" in names
    assert len(pred.margins) == 10
    assert pred.cleaned_text.startswith("expected credit loss ecl software")


def test_prediction_equals_pipeline_predict(classifier):
    titles = ["supply of desktop computers and printers", "construction of boundary wall", "procurement of ambulance"]
    preds = classifier.predict_many(titles)
    raw = classifier._pipeline.predict([p.cleaned_text for p in preds])
    for p, row in zip(preds, raw, strict=True):
        assert {d.domain for d in p.predicted} == {lab for lab, v in zip(classifier.labels, row, strict=True) if v == 1}


def test_empty_input_rejected(classifier):
    with pytest.raises(EmptyInputError):
        classifier.predict("  ***  ")
