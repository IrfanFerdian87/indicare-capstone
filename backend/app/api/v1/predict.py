"""INDICARE Backend API — endpoint prediksi klasifikasi gangguan.

Alur (sesuai Tahap 1 Bagian 2): teks keluhan -> ekstraksi fitur
(aturan Tahap 3) -> Random Forest v1 -> hasil + panduan awal.
Tidak ada training di sini, tidak ada LLM, tidak ada API eksternal.
"""
from fastapi import APIRouter

from app.chatbot.feature_extraction import (
    MODEL_FEATURES,
    detected_feature_names,
    extract_model_features,
)
from app.chatbot.response_generator import (
    DISCLAIMER,
    FOLLOW_UP_QUESTION,
    build_guidance,
    pick_pembuka,
)
from app.core.config import LOW_CONFIDENCE_THRESHOLD
from app.data.paket import dummy_paket_for
from app.data.store import normalize_service_no
from app.ml.model_loader import get_model_version, model_store
from app.ml.schemas import PredictRequest, PredictResponse

router = APIRouter()


@router.post("/predict", response_model=PredictResponse)
def predict(request: PredictRequest) -> PredictResponse:
    features = extract_model_features(request.summary)
    feature_vector = [features[name] for name in MODEL_FEATURES]

    predicted_class, probabilities = model_store.predict(feature_vector)
    confidence = probabilities[predicted_class]

    # Paket pelanggan (dummy, SIMULASI) kalau nomor internet diisi —
    # dipakai untuk menjelaskan paket di panduan INTERNET_LAMBAT.
    # Bukan fitur model; nomor yang tidak valid diabaikan saja.
    paket = None
    if request.service_no:
        normalized = normalize_service_no(request.service_no)
        if normalized is not None:
            paket = dummy_paket_for(normalized)

    # Keyakinan rendah atau tidak ada fitur yang terdeteksi sama sekali:
    # jangan memaksakan jawaban, tandai butuh pertanyaan lanjutan.
    needs_follow_up = bool(
        confidence < LOW_CONFIDENCE_THRESHOLD or not any(feature_vector)
    )

    return PredictResponse(
        predicted_class=predicted_class,
        probabilities=probabilities,
        confidence=confidence,
        features=features,
        detected_features=detected_feature_names(features),
        guidance=build_guidance(predicted_class, paket=paket, summary=request.summary),
        pembuka=pick_pembuka(predicted_class, request.summary, confidence),
        needs_follow_up=needs_follow_up,
        follow_up_question=FOLLOW_UP_QUESTION if needs_follow_up else None,
        model_version=get_model_version(),
        disclaimer=DISCLAIMER,
        paket=paket,
    )
