"""Pruebas de la API de despliegue (FastAPI)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tapabocas.api.app import create_app
from tapabocas.api.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "artifacts" / "modeling" / "selected_model.joblib"


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (64, 64), color=(120, 180, 220)) -> bytes:
    image = Image.new("RGB", size, color=color)
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.fixture()
def api_client(tmp_path: Path):
    if not MODEL_PATH.exists():
        pytest.skip("No existe el modelo local artifacts/modeling/selected_model.joblib")
    settings = Settings(
        model_path=MODEL_PATH,
        feedback_log_path=tmp_path / "feedback.jsonl",
        max_upload_mb=1,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client, settings


def test_health_ok(api_client):
    client, _settings = api_client
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True
    assert body["model_name"] == "svc_rbf_anova"
    assert "version" in body


def test_predict_valid_image(api_client):
    client, _settings = api_client
    image_bytes = _make_image_bytes("PNG")

    response = client.post(
        "/predict",
        files={"file": ("rostro.png", image_bytes, "image/png")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["label"] in {"WithMask", "WithoutMask"}
    assert body["class_id"] in {0, 1}
    assert isinstance(body["score"], float)
    assert body["score_type"] == "decision_function"
    assert body["model_name"] == "svc_rbf_anova"
    assert body["image_size"] == 64
    assert body["request_id"]


def test_predict_missing_file(api_client):
    client, _settings = api_client

    response = client.post("/predict")

    assert response.status_code == 400
    body = response.json()
    assert "file" in body["detail"]


def test_predict_unsupported_content_type(api_client):
    client, _settings = api_client

    response = client.post(
        "/predict",
        files={"file": ("nota.txt", b"hola", "text/plain")},
    )

    assert response.status_code == 400
    assert "Formato no soportado" in response.json()["detail"]


def test_predict_corrupted_image(api_client):
    client, _settings = api_client

    response = client.post(
        "/predict",
        files={"file": ("rota.png", b"not-an-image", "image/png")},
    )

    assert response.status_code == 400
    assert "imagen" in response.json()["detail"].lower()


def test_predict_too_large(api_client):
    client, settings = api_client
    # límite 1 MB en fixture; enviamos un payload un poco mayor.
    big_payload = b"a" * (settings.max_upload_bytes + 1)

    response = client.post(
        "/predict",
        files={"file": ("big.png", big_payload, "image/png")},
    )

    assert response.status_code == 413
    assert "máximo" in response.json()["detail"].lower()


def test_feedback_valid(api_client):
    client, settings = api_client

    response = client.post(
        "/feedback",
        json={
            "request_id": "req-123",
            "predicted_label": "WithMask",
            "corrected_label": "WithoutMask",
            "comment": "Etiqueta corregida en prueba",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"status": "recorded"}

    log_path = Path(settings.feedback_log_path)
    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["request_id"] == "req-123"
    assert record["predicted_label"] == "WithMask"
    assert record["corrected_label"] == "WithoutMask"
    assert record["comment"] == "Etiqueta corregida en prueba"


def test_feedback_invalid_label(api_client):
    client, _settings = api_client

    response = client.post(
        "/feedback",
        json={
            "request_id": "req-123",
            "predicted_label": "NoExiste",
            "corrected_label": "WithoutMask",
        },
    )

    assert response.status_code == 422
