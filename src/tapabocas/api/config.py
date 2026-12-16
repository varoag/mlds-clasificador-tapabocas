"""Configuración del servicio de despliegue por variables de entorno."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} debe ser un entero válido, recibido: {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    """Configuración de runtime del servicio."""

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    model_path: Path = Path("artifacts/modeling/selected_model.joblib")
    max_upload_mb: int = 5
    feedback_log_path: Path = Path("logs/feedback.jsonl")
    log_level: str = "INFO"
    cors_origins: str = "*"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            app_host=os.getenv("APP_HOST", cls.app_host),
            app_port=_env_int("APP_PORT", cls.app_port),
            model_path=Path(os.getenv("MODEL_PATH", str(cls.model_path))),
            max_upload_mb=_env_int("MAX_UPLOAD_MB", cls.max_upload_mb),
            feedback_log_path=Path(os.getenv("FEEDBACK_LOG_PATH", str(cls.feedback_log_path))),
            log_level=os.getenv("LOG_LEVEL", cls.log_level).upper(),
            cors_origins=os.getenv("CORS_ORIGINS", cls.cors_origins),
        )


def get_settings() -> Settings:
    """Carga configuración desde el entorno."""
    return Settings.from_env()

