FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencias del sistema mínimas (build tools no necesarias para wheels comunes)
RUN python -m pip install --upgrade pip

COPY pyproject.toml README.md ./
COPY src ./src
COPY artifacts/modeling/selected_model.joblib ./artifacts/modeling/selected_model.joblib

RUN python -m pip install ".[deploy]"

# Directorio para feedback/logs (puede montarse como volumen)
RUN mkdir -p /app/logs

ENV APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    MODEL_PATH=/app/artifacts/modeling/selected_model.joblib \
    FEEDBACK_LOG_PATH=/app/logs/feedback.jsonl

EXPOSE 8000

CMD ["uvicorn", "tapabocas.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
