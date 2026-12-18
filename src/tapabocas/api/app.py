"""Aplicación FastAPI para el clasificador de tapabocas."""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from tapabocas import __version__
from tapabocas.api.config import Settings, get_settings
from tapabocas.api.inference import InferenceService
from tapabocas.api.schemas import (
    ErrorResponse,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    PredictResponse,
)

LOGGER = logging.getLogger("tapabocas.api")
STATIC_DIR = Path(__file__).resolve().parent / "static"
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/jpg",
}


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _new_request_id() -> str:
    return str(uuid.uuid4())


def _append_feedback(feedback_path: Path, payload: dict[str, Any]) -> None:
    feedback_path.parent.mkdir(parents=True, exist_ok=True)
    with feedback_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Crea la aplicación FastAPI."""
    settings = settings or get_settings()
    _configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        service: InferenceService = app.state.inference
        try:
            service.load()
            app.state.model_load_error = None
            LOGGER.info(
                "Modelo cargado: name=%s path=%s image_size=%s",
                service.model_name,
                settings.model_path,
                service.image_size,
            )
        except Exception as exc:
            app.state.model_load_error = str(exc)
            LOGGER.exception("No se pudo cargar el modelo al iniciar: %s", exc)
        yield

    app = FastAPI(
        title="Tapabocas Classifier API",
        version=__version__,
        description="API de inferencia para clasificar imágenes con/sin tapabocas.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.inference = InferenceService(settings.model_path)
    app.state.model_load_error = None

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(detail=detail, request_id=request_id).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(detail="Solicitud inválida.", request_id=request_id).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        LOGGER.exception("Error no controlado request_id=%s", request_id)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                detail="Error interno del servidor.", request_id=request_id
            ).model_dump(),
        )

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or _new_request_id()
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        service: InferenceService = app.state.inference
        loaded = service.is_loaded
        return HealthResponse(
            status="ok" if loaded else "degraded",
            model_loaded=loaded,
            model_name=service.model_name if loaded else None,
            version=__version__,
        )

    @app.post(
        "/predict",
        response_model=PredictResponse,
        responses={
            400: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    async def predict(request: Request, file: UploadFile | None = None) -> PredictResponse:
        request_id: str = request.state.request_id
        service: InferenceService = app.state.inference
        if not service.is_loaded:
            raise HTTPException(status_code=503, detail="El modelo no está disponible.")

        if file is None:
            raise HTTPException(status_code=400, detail="Debe enviar una imagen en el campo 'file'.")
        if not file.filename and not file.content_type:
            raise HTTPException(status_code=400, detail="Debe enviar una imagen en el campo 'file'.")

        content_type = (file.content_type or "").lower().strip()
        if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail="Formato no soportado. Use una imagen JPG, PNG, WEBP o BMP.",
            )

        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="El archivo de imagen está vacío.")
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"La imagen excede el tamaño máximo de {settings.max_upload_mb} MB.",
            )

        try:
            result = service.predict(data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        LOGGER.info(
            "predict request_id=%s label=%s class_id=%s score=%.6f bytes=%s",
            request_id,
            result.label,
            result.class_id,
            result.score,
            len(data),
        )
        return PredictResponse(
            request_id=request_id,
            class_id=result.class_id,
            label=result.label,
            score=result.score,
            score_type=result.score_type,
            model_name=result.model_name,
            image_size=result.image_size,
        )

    @app.post("/feedback", response_model=FeedbackResponse, responses={400: {"model": ErrorResponse}})
    async def feedback(request: Request, payload: FeedbackRequest) -> FeedbackResponse:
        request_id: str = request.state.request_id
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": payload.request_id,
            "predicted_label": payload.predicted_label,
            "corrected_label": payload.corrected_label,
            "comment": payload.comment,
            "source_request_id": request_id,
        }
        try:
            _append_feedback(settings.feedback_log_path, record)
        except OSError as exc:
            LOGGER.exception("No se pudo registrar feedback request_id=%s", payload.request_id)
            raise HTTPException(status_code=500, detail="No se pudo registrar la corrección.") from exc

        LOGGER.info(
            "feedback request_id=%s predicted=%s corrected=%s",
            payload.request_id,
            payload.predicted_label,
            payload.corrected_label,
        )
        return FeedbackResponse(status="recorded")

    @app.get("/", include_in_schema=False, response_model=None)
    async def index() -> FileResponse | JSONResponse:
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse(
            {
                "service": "tapabocas-api",
                "version": __version__,
                "docs": "/docs",
                "health": "/health",
            }
        )

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app


app = create_app()

