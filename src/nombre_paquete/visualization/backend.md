# Backend de la capa de despliegue (histórico)

> **Estado:** documento de diseño original. La implementación real está en `src/tapabocas/api/`.

## Implementación real

- Código: `src/tapabocas/api/app.py`, `src/tapabocas/api/inference.py`, `src/tapabocas/api/config.py`, `src/tapabocas/api/schemas.py`
- Modelo consumido: `artifacts/modeling/selected_model.joblib` (configurable por `MODEL_PATH`)
- Predicción: reutiliza `tapabocas.modeling.features.extract_features` (sin duplicar lógica)

## Endpoints implementados

| Endpoint | Método | Descripción |
|---|---|---|
| `/health` | GET | Estado del servicio y carga del modelo |
| `/predict` | POST | Recibe imagen (`multipart/form-data`, campo `file`) y devuelve clase + score |
| `/feedback` | POST | Registra corrección humana en JSONL |
| `/` | GET | Sirve el frontend estático (si existe) |

## Variables de entorno

- `APP_HOST` (default `0.0.0.0`)
- `APP_PORT` (default `8000`)
- `MODEL_PATH` (default `artifacts/modeling/selected_model.joblib`)
- `MAX_UPLOAD_MB` (default `5`)
- `FEEDBACK_LOG_PATH` (default `logs/feedback.jsonl`)
- `LOG_LEVEL` (default `INFO`)
- `CORS_ORIGINS` (default `*`)

Ver detalle operativo en `docs/deployment/deploymentdoc.md`.
