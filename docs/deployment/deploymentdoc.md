# Despliegue del clasificador de tapabocas (Fase 4)

Guía principal para ejecutar el servicio de inferencia del clasificador de tapabocas (`WithMask` / `WithoutMask`).

## Resumen

- **Tipo:** API web + frontend estático mínimo (FastAPI).
- **Modelo:** `artifacts/modeling/selected_model.joblib` (SVC RBF + ANOVA + StandardScaler, Fase 3).
- **Inferencia:** reutiliza `tapabocas.modeling.features.extract_features` (HOG + LBP + histograma RGB).
- **Estado:** servicio stateless; el modelo se carga una sola vez al iniciar.
- **Destino de referencia:** Docker local. Opción cloud documentada (demo): **Render (plan free)**.

Documentos relacionados:
- `docs/deployment/deployment_architecture.md` (arquitectura)
- `docs/deployment/infrastructure.md` (infraestructura)
- `docs/deployment/costs_and_maintenance.md` (costos y mantenimiento)
- `docs/deployment/implementation_plan.md` (plan de implementación)

## Prerrequisitos

- Python 3.10+ (probado en 3.13)
- `pip`
- Modelo disponible en `artifacts/modeling/selected_model.joblib`
- (Opcional) Docker Desktop / Docker Engine + Docker Compose

## Instalación local

Desde la raíz del repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,deploy]"
```

## Ejecución local (API + frontend)

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn tapabocas.api.app:app --host 127.0.0.1 --port 8000
```

Abrir:
- Frontend: http://127.0.0.1:8000/
- Salud: http://127.0.0.1:8000/health
- Docs OpenAPI (Swagger): http://127.0.0.1:8000/docs

## Variables de entorno

| Variable | Default | Descripción |
|---|---:|---|
| `APP_HOST` | `0.0.0.0` | Host de escucha |
| `APP_PORT` | `8000` | Puerto de escucha |
| `MODEL_PATH` | `artifacts/modeling/selected_model.joblib` | Ruta al modelo `.joblib` |
| `MAX_UPLOAD_MB` | `5` | Tamaño máximo de imagen (MB) |
| `FEEDBACK_LOG_PATH` | `logs/feedback.jsonl` | Archivo JSONL de correcciones humanas |
| `LOG_LEVEL` | `INFO` | Nivel de logs |
| `CORS_ORIGINS` | `*` | Orígenes CORS permitidos (separados por coma). Restringir fuera de local. |

Ejemplo (PowerShell):

```powershell
$env:MODEL_PATH="artifacts/modeling/selected_model.joblib"
$env:MAX_UPLOAD_MB="5"
uvicorn tapabocas.api.app:app --host 127.0.0.1 --port 8000
```

## API

### `GET /health`

Respuesta (200):
```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "svc_rbf_anova",
  "version": "0.2.0"
}
```

### `POST /predict`

- Request: `multipart/form-data`
- Campo: `file` (imagen JPG/PNG/WEBP/BMP)

Ejemplo (curl):
```bash
curl -X POST "http://127.0.0.1:8000/predict" \
  -H "accept: application/json" \
  -F "file=@data/example/example_image.jpg"
```

Respuesta (200):
```json
{
  "request_id": "uuid",
  "class_id": 0,
  "label": "WithMask",
  "score": -0.824005,
  "score_type": "decision_function",
  "model_name": "svc_rbf_anova",
  "image_size": 64
}
```

Errores esperados:
- `400`: archivo faltante, formato no soportado, imagen vacía/dañada
- `413`: imagen excede `MAX_UPLOAD_MB`
- `422`: payload inválido
- `503`: modelo no disponible
- `500`: error interno

### `POST /feedback`

Request JSON:
```json
{
  "request_id": "uuid",
  "predicted_label": "WithMask",
  "corrected_label": "WithoutMask",
  "comment": "opcional"
}
```

Respuesta (200):
```json
{"status":"recorded"}
```

El feedback se agrega como una línea JSON en `FEEDBACK_LOG_PATH` (JSONL). No se guardan imágenes.

## Ejecución con Docker

### Build

```powershell
docker build -t tapabocas-api .
```

### Run

```powershell
docker run --rm -p 8000:8000 --name tapabocas-api tapabocas-api
```

Con volumen para feedback/logs:

```powershell
docker run --rm -p 8000:8000 -v ${PWD}/logs:/app/logs --name tapabocas-api tapabocas-api
```

Con modelo externo (sin reconstruir imagen):

```powershell
docker run --rm -p 8000:8000 \
  -e MODEL_PATH=/models/selected_model.joblib \
  -v ${PWD}/artifacts/modeling/selected_model.joblib:/models/selected_model.joblib:ro \
  -v ${PWD}/logs:/app/logs \
  --name tapabocas-api tapabocas-api
```

### Docker Compose

```powershell
docker compose up --build
```

Detener:
```powershell
docker compose down
```

## Despliegue en Render (opción cloud gratuita para demo)

> Opción documentada para **mostrar** el proyecto (no entorno productivo crítico).

Configuración sugerida (Render Web Service):
- Tipo: **Web Service**
- Runtime: **Docker** (usar el `Dockerfile` del repo)
- Plan: **Free**
- Puerto: Render asigna `PORT`; usar comando de inicio compatible:
  - `uvicorn tapabocas.api.app:app --host 0.0.0.0 --port $PORT`
- Variables de entorno:
  - `MODEL_PATH=/app/artifacts/modeling/selected_model.joblib`
  - `MAX_UPLOAD_MB=5`
  - `LOG_LEVEL=INFO`
  - `CORS_ORIGINS=https://<tu-servicio>.onrender.com` (o `*` solo para demo)

Limitaciones del plan free (a documentar):
- Puede entrar en suspensión por inactividad y tardar en "despertar" (cold start).
- Recursos limitados; no apto para carga alta.
- Sin SLA/garantías de disponibilidad para uso crítico.
- El filesystem puede no ser persistente entre despliegues/instancias: el feedback JSONL puede perderse; para persistencia real usar almacenamiento externo.

## Verificación E2E (manual)

1. Levantar el servicio (local o Docker).
2. Verificar salud:
   ```powershell
   curl http://127.0.0.1:8000/health
   ```
3. Enviar una predicción:
   ```powershell
   curl -X POST "http://127.0.0.1:8000/predict" -F "file=@data/example/example_image.jpg"
   ```
4. Abrir `http://127.0.0.1:8000/`, cargar una imagen y confirmar que se muestra el resultado.
5. Enviar una corrección desde la UI y validar que se crea/actualiza `logs/feedback.jsonl`.

## Pruebas automatizadas

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

Las pruebas API usan `FastAPI TestClient` y el modelo local `artifacts/modeling/selected_model.joblib`.

## Troubleshooting

- **`Modelo no está disponible` / no carga al iniciar**
  - Verificar `MODEL_PATH`.
  - Confirmar que el archivo `.joblib` existe y corresponde al modelo de Fase 3.
- **Error al cargar joblib por versión de scikit-learn**
  - Alinear versiones de `scikit-learn`/`joblib` con el entorno que generó el artefacto.
  - Reconstruir imagen Docker después de ajustar dependencias.
- **`413` imagen demasiado grande**
  - Aumentar `MAX_UPLOAD_MB` (con criterio) o reducir el tamaño de la imagen.
- **`400` formato no soportado / imagen dañada**
  - Usar JPG/PNG/WEBP/BMP válido.
- **Docker no construye/arranca**
  - Verificar que Docker Desktop/daemon esté activo.
  - Revisar logs: `docker logs tapabocas-api`.
- **Feedback no aparece**
  - Verificar `FEEDBACK_LOG_PATH` y permisos de escritura.
  - Si se ejecuta en contenedor, montar volumen en `/app/logs`.

## Alcance y seguridad

- Prototipo académico: no usar para decisiones automáticas.
- No se persisten imágenes subidas.
- CORS por defecto permisivo para desarrollo; restringir en despliegues reales.
- No hay autenticación/autorización (fuera de alcance).
