from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import AdminUser
from app.core.errors import ServiceUnavailableError, ValidationAppError
from app.ml.predictor import EmptyInputError
from app.schemas.tender import DomainPredictionOut, DomainPredictionRequest, DomainScoreOut, ModelStatusOut
from app.services.classification_service import get_classifier

router = APIRouter(prefix="/api/ml", tags=["ml"])


@router.get("/status", response_model=ModelStatusOut)
def status(_admin: AdminUser) -> ModelStatusOut:
    _, st = get_classifier()
    return ModelStatusOut(
        loaded=st.loaded,
        sklearn_runtime=st.sklearn_runtime,
        sklearn_trained=st.sklearn_trained,
        sha256_verified=bool(st.loaded and st.sha256_expected and st.sha256_actual == st.sha256_expected),
        labels=st.labels,
        error=st.error,
    )


@router.post("/predict-domain", response_model=DomainPredictionOut)
def predict(body: DomainPredictionRequest, _admin: AdminUser) -> DomainPredictionOut:
    """Suggest tender domains from a title (decision margins, not probabilities)."""
    clf, st = get_classifier()
    if clf is None:
        raise ServiceUnavailableError(f"The domain model is not available: {st.error}", code="model_unavailable")
    try:
        p = clf.predict(body.title, body.description)
    except EmptyInputError as exc:
        raise ValidationAppError(str(exc)) from exc
    return DomainPredictionOut(
        cleaned_text=p.cleaned_text,
        predicted_domains=[DomainScoreOut(domain=d.domain, margin=round(d.margin, 4)) for d in p.predicted],
        margins=[DomainScoreOut(domain=d.domain, margin=round(d.margin, 4)) for d in p.margins],
        used_description=p.used_description,
    )
