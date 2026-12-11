"""INDICARE Backend API — endpoint health check."""
from fastapi import APIRouter

from app.ml.model_loader import get_model_version, model_store
from app.ml.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        model_loaded=model_store.loaded,
        model_version=get_model_version(),
        n_features=len(model_store.features),
        features=list(model_store.features),
        classes=list(model_store.classes),
    )
