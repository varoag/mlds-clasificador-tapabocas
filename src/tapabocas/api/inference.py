"""Servicio de inferencia para el clasificador de tapabocas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from tapabocas.modeling.features import extract_features

DEFAULT_LABEL_NAMES: dict[int, str] = {0: "WithMask", 1: "WithoutMask"}


@dataclass(frozen=True)
class PredictionResult:
    """Resultado de una inferencia."""

    class_id: int
    label: str
    score: float
    score_type: str
    model_name: str
    image_size: int


class InferenceService:
    """Carga el modelo de tapabocas y ejecuta predicciones en memoria."""

    def __init__(self, model_path: str | Path) -> None:
        self.model_path = Path(model_path)
        self._model: Any | None = None
        self._model_name: str = "unknown"
        self._image_size: int = 64
        self._label_names: dict[int, str] = DEFAULT_LABEL_NAMES.copy()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def image_size(self) -> int:
        return self._image_size

    @property
    def label_names(self) -> dict[int, str]:
        return dict(self._label_names)

    def load(self) -> None:
        """Carga el artefacto joblib una sola vez."""
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"No existe el modelo: {self.model_path}. "
                "Define MODEL_PATH o verifica artifacts/modeling/selected_model.joblib."
            )

        artifact = joblib.load(self.model_path)
        if not isinstance(artifact, dict) or "model" not in artifact:
            raise ValueError("El archivo de modelo no tiene el formato esperado.")

        model = artifact["model"]
        if not hasattr(model, "predict"):
            raise ValueError("El modelo cargado no implementa predict().")

        image_size = int(artifact.get("image_size", 64))
        if image_size < 16:
            raise ValueError("image_size inválido en el artefacto del modelo.")

        raw_labels = artifact.get("label_names", DEFAULT_LABEL_NAMES)
        label_names: dict[int, str] = {}
        if isinstance(raw_labels, dict):
            for key, value in raw_labels.items():
                label_names[int(key)] = str(value)
        if not label_names:
            label_names = DEFAULT_LABEL_NAMES.copy()

        self._model = model
        self._model_name = str(artifact.get("model_name", "modelo"))
        self._image_size = image_size
        self._label_names = label_names

    def predict(self, image_bytes: bytes) -> PredictionResult:
        """Predice la clase de una imagen a partir de bytes."""
        if not self.is_loaded:
            raise RuntimeError("El modelo no está cargado. Llama load() antes de predecir.")
        if not isinstance(image_bytes, (bytes, bytearray, memoryview)) or not bytes(image_bytes):
            raise ValueError("La imagen está vacía o no tiene un formato de bytes válido.")

        raw = bytes(image_bytes)
        features = extract_features(raw, image_size=self._image_size).reshape(1, -1)
        pred = int(self._model.predict(features)[0])
        label = self._label_names.get(pred, str(pred))

        score, score_type = self._compute_score(features)
        return PredictionResult(
            class_id=pred,
            label=label,
            score=score,
            score_type=score_type,
            model_name=self._model_name,
            image_size=self._image_size,
        )

    def _compute_score(self, features: np.ndarray) -> tuple[float, str]:
        """Calcula un score de confianza/decisión según capacidades del modelo."""
        model = self._model
        if model is None:
            raise RuntimeError("El modelo no está cargado.")

        if hasattr(model, "decision_function"):
            score = model.decision_function(features)
            return float(np.ravel(score)[0]), "decision_function"

        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(features)[0]
            return float(np.max(proba)), "predict_proba"

        # Fallback defensivo (no esperado para los modelos actuales).
        return 0.0, "none"

