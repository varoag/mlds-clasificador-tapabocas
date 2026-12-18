# Infraestructura de despliegue — Clasificador de tapabocas

## 1. Resumen

La solución se despliega como un servicio web stateless en un contenedor (o proceso local) que expone una API FastAPI y un frontend estático.

- **Componente principal:** `tapabocas-api` (FastAPI + Uvicorn)
- **Artefacto ML:** `artifacts/modeling/selected_model.joblib`
- **Puerto:** `8000` (local/Docker). En Render se usa `$PORT`.
- **Persistencia:** solo logs/feedback JSONL (opcional). No se guardan imágenes.

## 2. Topologías

### 2.1 Local (desarrollo)

```text
Navegador -> http://127.0.0.1:8000 (Uvicorn/FastAPI) -> InferenceService -> joblib model
```

- Ejecución: `uvicorn tapabocas.api.app:app --host 127.0.0.1 --port 8000`
- Uso: desarrollo, pruebas, demo local.

### 2.2 Docker local (referencia reproducible)

```text
Navegador -> localhost:8000 -> Contenedor tapabocas-api (Uvicorn) -> modelo en imagen (/app/artifacts/...)
                                      |
                                      +-> volumen opcional ./logs:/app/logs
```

- Build: `docker build -t tapabocas-api .`
- Run: `docker run --rm -p 8000:8000 tapabocas-api`
- Uso: demo reproducible y empaquetado.

### 2.3 Render (cloud free, demo para mostrar)

```text
Internet -> HTTPS Render -> contenedor Docker (uvicorn --port $PORT) -> modelo en imagen
```

- Tipo: Render Web Service (Docker, plan Free)
- Uso: exhibición/demo pública del proyecto.
- Limitaciones: cold start/suspensión por inactividad, recursos limitados, sin SLA, filesystem efímero.

## 3. Componentes

| Componente | Responsabilidad | Implementación |
|---|---|---|
| Frontend estático | Carga imagen, muestra resultado, envía corrección | `src/tapabocas/api/static/*` |
| API | Endpoints HTTP, validación, manejo de errores | `src/tapabocas/api/app.py` |
| Servicio de inferencia | Carga modelo y predice | `src/tapabocas/api/inference.py` |
| Extracción de features | HOG+LBP+RGB (misma lógica del entrenamiento) | `src/tapabocas/modeling/features.py` |
| Artefacto de modelo | Clasificador entrenado (Fase 3) | `artifacts/modeling/selected_model.joblib` |
| Log de feedback | Registro de correcciones humanas | `logs/feedback.jsonl` (configurable) |

## 4. Configuración y puertos

| Variable | Default | Nota |
|---|---:|---|
| `APP_HOST` | `0.0.0.0` | En contenedor debe escuchar en 0.0.0.0 |
| `APP_PORT` | `8000` | Puerto interno/local |
| `MODEL_PATH` | `artifacts/modeling/selected_model.joblib` | Montable como volumen |
| `MAX_UPLOAD_MB` | `5` | Límite de carga |
| `FEEDBACK_LOG_PATH` | `logs/feedback.jsonl` | Montar volumen para persistir |
| `LOG_LEVEL` | `INFO` | `DEBUG/INFO/WARNING/ERROR` |
| `CORS_ORIGINS` | `*` | Restringir en despliegue público |

## 5. Almacenamiento

- **Imágenes:** no se almacenan. Se procesan en memoria por request.
- **Modelo:** archivo `.joblib` leído en startup (solo lectura).
- **Feedback:** archivo JSONL append-only.
  - Local/Docker con volumen: persiste en host.
  - Render free: puede perderse (filesystem efímero). Para producción usar almacenamiento externo (S3/DB) — fuera de alcance.

## 6. Seguridad mínima

- Validación de entrada: campo `file` requerido, tipo de contenido de imagen permitido, límite de tamaño (`MAX_UPLOAD_MB`).
- Errores controlados sin stack traces al cliente.
- CORS configurable (por defecto `*` para desarrollo/demo local).
- Sin autenticación (prototipo académico). Si se expone públicamente, agregar auth/rate limit.
- No persistencia de imágenes para reducir exposición de datos.
- Recomendación: no subir datos sensibles/fotos reales sin consentimiento.

## 7. Observabilidad

- `GET /health`: estado del servicio y `model_loaded`.
- Logs de aplicación (stdout) con eventos de carga de modelo, predicción y feedback.
- `request_id` por request (también en header `X-Request-ID`).
- Errores de inferencia/validación con códigos HTTP claros.

## 8. Escalabilidad

- El servicio es **stateless**: puede escalar horizontalmente con múltiples réplicas detrás de un balanceador.
- El modelo se carga en memoria por instancia (costo de RAM por réplica).
- Cuello de botella principal: CPU para extracción de features (HOG/LBP) por imagen.
- Para mayor escala (fuera de alcance): cola de trabajos, autoscaling, cache, almacenamiento externo de feedback, monitoreo centralizado.

## 9. Consideraciones de compatibilidad

- El modelo `.joblib` depende de versiones compatibles de `scikit-learn`/`joblib`.
- La imagen Docker instala dependencias desde `pyproject.toml`; se recomienda fijar versiones para reproducibilidad al publicar.
- Python 3.13-slim usado en Docker para alinearse con el entorno de desarrollo.
