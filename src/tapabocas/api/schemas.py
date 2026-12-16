"""Esquemas Pydantic para la API de despliegue."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Respuesta del endpoint de salud."""

    status: Literal["ok", "degraded"]
    model_loaded: bool
    model_name: str | None = None
    version: str


class PredictResponse(BaseModel):
    """Respuesta de inferencia para una imagen."""

    request_id: str
    class_id: int
    label: str
    score: float
    score_type: str
    model_name: str
    image_size: int


class FeedbackRequest(BaseModel):
    """Corrección humana sobre una predicción."""

    request_id: str = Field(min_length=1)
    predicted_label: Literal["WithMask", "WithoutMask"]
    corrected_label: Literal["WithMask", "WithoutMask"]
    comment: str | None = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    """Confirmación de registro de feedback."""

    status: Literal["recorded"]


class ErrorResponse(BaseModel):
    """Error estándar de la API."""

    detail: str
    request_id: str | None = None

