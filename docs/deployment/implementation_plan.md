# Plan de implementación progresivo — Despliegue (Fase 4)

> Estado: **plan detallado (sin implementación aún)**. Este plan define el orden recomendado para implementar la arquitectura descrita en `deployment_architecture.md`.

## Principios

- Avanzar en incrementos pequeños y verificables (cada paso deja algo ejecutable).
- Reutilizar el código existente: `tapabocas.modeling.features.extract_features` y el artefacto `artifacts/modeling/selected_model.joblib`.
- No romper el flujo actual (EDA/preprocesamiento/modelado/predict CLI).
- Mantener el servicio **stateless** y el modelo cargado una sola vez.
- Documentar en paralelo al código (no dejar docs para el final).

## Mapa de entregables por rúbrica

| Rúbrica | Entregable concreto |
|---|---|
| Código de despliegue funcional, eficiente y escalable | `src/tapabocas/api/*`, `Dockerfile`, `docker-compose.yml`, tests API, modelo cargado en startup, diseño stateless |
| Documentación de despliegue e infraestructura detallada, clara y estructurada | `docs/deployment/deploymentdoc.md`, `deployment_architecture.md`, `infrastructure.md`, ejemplos de request/response, troubleshooting |
| Costos y mantenimiento de infraestructura | `docs/deployment/costs_and_maintenance.md` (opciones, supuestos, costos por componente, plan de mantenimiento/monitoreo) |

---

## Paso 0 — Preparación y decisiones (corto) ✅ (decisiones aceptadas)

**Objetivo:** cerrar decisiones para evitar retrabajo.

**Decisiones aceptadas**
- [x] **Destino de referencia:** Docker local + 1 opción cloud documentada, gratuita y sencilla, solo para mostrar. **Cloud elegida:** Render (plan free, demo).
- [x] **Ubicación del código web:** `src/tapabocas/api/` (backend + frontend estático). Se alinearán las docs legadas de `src/nombre_paquete/visualization/`.
- [x] **Alcance frontend:** carga + predicción + **corrección humana** (`POST /feedback`).
- [x] **Manejo del artefacto en Docker:** copiar el modelo en la imagen por defecto + soportar `MODEL_PATH` por variable de entorno.
- [x] **Política de datos:** no persistir imágenes; solo logs/feedback.

**Salida:** decisiones registradas en `deployment_architecture.md` y en este plan.

**Aceptación:** no hay ambigüedad de rutas/alcance.

---

## Paso 1 — Dependencias y estructura base

**Objetivo:** crear la base del paquete de despliegue sin romper lo existente.

**Tareas**
- [ ] Actualizar `pyproject.toml`:
  - agregar extra `deploy` con `fastapi`, `uvicorn[standard]`, `python-multipart`.
  - (opcional) script `tapabocas-api` / entrypoint.
  - mantener dependencias actuales.
- [ ] Crear paquete `src/tapabocas/api/__init__.py`.
- [ ] Crear módulos vacíos/placeholder: `app.py`, `inference.py`, `schemas.py`, `config.py`.
- [ ] Crear `.dockerignore`.

**Archivos**
- `pyproject.toml`
- `src/tapabocas/api/__init__.py`
- `src/tapabocas/api/app.py`
- `src/tapabocas/api/inference.py`
- `src/tapabocas/api/schemas.py`
- `src/tapabocas/api/config.py`
- `.dockerignore`

**Verificación**
```powershell
python -m pip install -e ".[dev,deploy]"
python -c "import tapabocas.api; print('ok')"
```

**Aceptación:** el paquete instala y se importa.

---

## Paso 2 — Servicio de inferencia (núcleo)

**Objetivo:** encapsular la carga del modelo y la predicción en una clase reutilizable.

**Tareas**
- [ ] Implementar `config.py` (leer env vars: `MODEL_PATH`, `MAX_UPLOAD_MB`, `LOG_LEVEL`, etc.).
- [ ] Implementar `InferenceService` en `inference.py`:
  - `load()` carga joblib y metadata (`image_size`, `model_name`, `label_names`).
  - `predict(image_bytes)` → `class_id`, `label`, `score`, `score_type`.
  - valida modelo cargado / bytes inválidos.
- [ ] Reutilizar `extract_features` (no duplicar lógica).
- [ ] Manejar score: `decision_function` si existe; `predict_proba` si existe.

**Verificación**
```powershell
python -c "from tapabocas.api.inference import InferenceService; s=InferenceService('artifacts/modeling/selected_model.joblib'); s.load(); print(s.model_name)"
```

**Aceptación:** predice una imagen de ejemplo sin levantar servidor.

---

## Paso 3 — API HTTP (FastAPI)

**Objetivo:** exponer inferencia como servicio web funcional.

**Tareas**
- [ ] Definir schemas Pydantic (`HealthResponse`, `PredictResponse`, `FeedbackRequest`).
- [ ] Implementar `app.py`:
  - evento `startup`: cargar modelo.
  - `GET /health`.
  - `POST /predict` (multipart `file`).
  - `POST /feedback` (append JSONL / log).
  - manejo de errores (400/413/422/500).
  - `request_id` por request.
- [ ] Servir frontend estático (montar `/` o `/static`).

**Verificación**
```powershell
uvicorn tapabocas.api.app:app --host 127.0.0.1 --port 8000
# en otra terminal:
curl http://127.0.0.1:8000/health
```

**Aceptación:** health responde OK y predict devuelve JSON válido para una imagen.

---

## Paso 4 — Frontend mínimo

**Objetivo:** permitir prueba manual end-to-end por un revisor.

**Tareas**
- [ ] Crear `src/tapabocas/api/static/index.html`:
  - selector de imagen + preview,
  - botón "Clasificar",
  - resultado (clase, score, request_id),
  - acción "Corregir etiqueta" (envía feedback),
  - aviso: "prototipo académico, no decisión automática".
- [ ] JS (`app.js`) con `fetch` a `/predict` y `/feedback`.
- [ ] CSS simple (`styles.css`).

**Verificación**
- Abrir `http://127.0.0.1:8000/` en navegador.
- Cargar `data/example/example_image.jpg` (o cualquier imagen local).
- Confirmar resultado visible y feedback registrado.

**Aceptación:** flujo completo cargar → predecir → mostrar → corregir.

---

## Paso 5 — Pruebas automatizadas

**Objetivo:** asegurar funcionalidad y evitar regresiones.

**Tareas**
- [ ] Agregar `tests/test_api.py` (FastAPI `TestClient`).
  - health OK con modelo cargado (o mock según estrategia).
  - predict con imagen válida (fixture pequeña).
  - predict sin archivo / tipo inválido / archivo dañado.
  - feedback válido.
- [ ] Mantener tests existentes pasando.

**Verificación**
```powershell
pytest -q
```

**Aceptación:** tests nuevos + existentes en verde.

---

## Paso 6 — Contenerización (Docker)

**Objetivo:** despliegue reproducible y portable.

**Tareas**
- [ ] Crear `Dockerfile`:
  - base `python:3.12-slim` (o 3.13 según compatibilidad).
  - copiar `pyproject.toml`, `src/`, `artifacts/modeling/selected_model.joblib`.
  - instalar `.[deploy]`.
  - exponer `8000`, cmd uvicorn.
- [ ] Crear `docker-compose.yml` (puerto, env vars, volumen opcional para logs/modelo).
- [ ] Crear `.dockerignore` (`.venv`, `data/raw`, `reports`, `__pycache__`, `.git`, etc., cuidando incluir el modelo).

**Verificación**
```powershell
docker build -t tapabocas-api .
docker run --rm -p 8000:8000 tapabocas-api
# probar /health y /predict
```

**Aceptación:** contenedor levanta y responde igual que local.

---

## Paso 7 — Documentación de despliegue e infraestructura

**Objetivo:** cumplir rúbrica de documentación.

**Tareas**
- [ ] Actualizar `docs/deployment/deploymentdoc.md` (guía principal real):
  - resumen, prerequisitos, instalación local, ejecución local, Docker, variables, API, verificación E2E, troubleshooting.
- [ ] Completar `docs/deployment/infrastructure.md`:
  - topología local/Docker/cloud, componentes, puertos, almacenamiento, seguridad mínima, observabilidad.
- [ ] Completar `docs/deployment/costs_and_maintenance.md`:
  - opciones (local/on-prem + Render plan free como demo), supuestos, drivers de costo, estimación cualitativa/cuantitativa aproximada, plan de mantenimiento.
- [ ] Actualizar `src/nombre_paquete/visualization/*.md` para eliminar rutas rotas o marcarlos como históricos.
- [ ] Actualizar `README.md` con sección de despliegue.

**Aceptación:** un tercero puede levantar el servicio siguiendo solo la documentación.

---

## Paso 8 — Costos y mantenimiento (contenido mínimo requerido)

**Objetivo:** dejar evidencia explícita para la rúbrica.

**Tareas (contenido del doc)**
- [ ] Costos:
  - local/on-prem: $0 infra incremental (equipo existente), costo de energía/tiempo.
  - Docker local: $0.
  - Render (plan free, demo/mostrar): $0 en el plan gratuito; documentar limitaciones (sleep por inactividad, arranque en frío, recursos acotados, sin SLA) y supuestos (tráfico bajo, 1 réplica, sin GPU).
  - aclarar supuestos y drivers de costo.
- [ ] Mantenimiento:
  - monitoreo (`/health`, logs, tasa de errores).
  - actualización de dependencias y parcheo de imagen base.
  - versionado/reemplazo de modelo (`MODEL_PATH`, validación antes de publicar).
  - respaldo de logs/feedback.
  - reentrenamiento cuando cambie la distribución de datos.
  - checklist mensual/trimestral.

**Aceptación:** el documento responde "cuánto cuesta" y "qué hay que mantener".

---

## Paso 9 — Verificación final y cierre

**Objetivo:** evidencia de cumplimiento.

**Checklist final**
- [ ] `pytest -q` verde.
- [ ] `uvicorn` local funciona.
- [ ] Docker build/run funciona.
- [ ] `GET /health` OK.
- [ ] `POST /predict` devuelve predicción para imagen válida.
- [ ] Frontend muestra resultado y registra corrección.
- [ ] Docs completas y enlazadas desde README.
- [ ] Artefacto/modelo y versiones documentados.

**Evidencia a capturar (para entrega)**
- captura de `/health`
- captura de predicción en UI
- salida de `pytest`
- comando Docker usado
- enlace/ruta a docs

---

## Orden recomendado de ejecución (resumen)

1. Paso 0 decisiones
2. Paso 1 dependencias/estructura
3. Paso 2 servicio de inferencia
4. Paso 3 API
5. Paso 4 frontend
6. Paso 5 tests
7. Paso 6 Docker
8. Paso 7-8 documentación infra/costos/mantenimiento
9. Paso 9 verificación final

## Riesgos operativos a vigilar durante la implementación

- **Mismatch sklearn/joblib** (ya visto: modelo guardado con 1.9.1): fijar versión en `pyproject`/imagen.
- **Peso del repo/imagen** por `train.parquet` y artefactos: `.dockerignore` debe excluir datos pesados innecesarios.
- **Rutas Windows/Linux**: usar `pathlib` y `MODEL_PATH`.
- **CORS**: restringir en despliegue no local.
- **No persistir imágenes**: solo procesar en memoria.

## Definición de "hecho" (Fase 4)

La fase está completa cuando un revisor puede levantar el servicio (local o Docker), enviar una imagen, recibir la predicción y dejar una corrección, y cuando la documentación permite reproducir eso e incluye infraestructura + costos + mantenimiento.
