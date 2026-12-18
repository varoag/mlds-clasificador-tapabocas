# Capa de despliegue: visualización (histórico / alineación)

> **Estado:** esta carpeta queda como **documentación legada de planeación** de la Fase 4. La implementación real vive en `src/tapabocas/api/`.

## Implementación real (Fase 4)

- **Backend + frontend estático:** `src/tapabocas/api/`
  - `app.py`: FastAPI (`/health`, `/predict`, `/feedback`, `/`)
  - `inference.py`: carga del modelo joblib y predicción
  - `schemas.py`: contratos Pydantic
  - `config.py`: configuración por variables de entorno
  - `static/`: `index.html`, `app.js`, `styles.css`
- **Modelo:** `artifacts/modeling/selected_model.joblib` (cargado una sola vez al iniciar)
- **Guía principal de despliegue:** `docs/deployment/deploymentdoc.md`
- **Arquitectura:** `docs/deployment/deployment_architecture.md`
- **Infraestructura y costos:** `docs/deployment/infrastructure.md`, `docs/deployment/costs_and_maintenance.md`

## Contrato implementado (resumen)

| Elemento | Implementación |
|---|---|
| Entrada | `POST /predict` con `multipart/form-data` campo `file` (imagen JPG/PNG/WEBP/BMP) |
| Salida | `request_id`, `class_id`, `label` (`WithMask`/`WithoutMask`), `score`, `score_type`, `model_name`, `image_size` |
| Errores | 400 (archivo faltante/formato inválido/imagen dañada), 413 (muy grande), 422 (payload inválido), 500/503 (error interno/modelo no disponible) |
| Corrección | `POST /feedback` registra corrección humana en JSONL (sin alterar la predicción original) |

## Nota sobre rutas legadas

Los documentos originales de esta carpeta referenciaban `src/nombre_paquete/...` como nombre de planeación. El paquete real del proyecto es `src/tapabocas/`.
