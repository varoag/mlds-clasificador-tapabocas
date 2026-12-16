# Arquitectura de despliegue (Fase 4) — Clasificador de tapabocas

> Estado: **plan de arquitectura (documento de diseño)**. No hay código de despliegue implementado todavía. Este documento define la arquitectura objetivo que se implementará progresivamente.

## 1. Objetivo

Desplegar el clasificador binario de tapabocas (`WithMask` / `WithoutMask`) como un servicio web pequeño, reproducible y fácil de operar, que permita a un revisor:

1. cargar una fotografía con un rostro principal visible,
2. obtener la clase estimada y un score de decisión,
3. registrar una corrección humana cuando el resultado sea incorrecto.

La arquitectura prioriza simplicidad, trazabilidad y reproducibilidad (contexto académico), manteniendo un diseño **stateless** que pueda escalar horizontalmente.

## 2. Alcance

### Incluye
- Servicio HTTP para inferencia del modelo ya entrenado (`artifacts/modeling/selected_model.joblib`).
- Frontend web mínimo para carga de imagen, visualización de resultado y corrección.
- Empaquetado en contenedor Docker.
- Documentación de despliegue, infraestructura, costos y mantenimiento.
- Pruebas básicas de API y verificación extremo a extremo.

### No incluye
- Entrenamiento/reentrenamiento automático del modelo.
- Autenticación/autorización de usuarios (prototipo académico).
- Persistencia de imágenes en base de datos.
- Detección de múltiples rostros, video o streaming.
- Orquestación Kubernetes (se deja como evolución).

## 3. Componente de modelo (insumo de despliegue)

| Elemento | Valor |
|---|---|
| Artefacto | `artifacts/modeling/selected_model.joblib` |
| Modelo seleccionado | `svc_rbf_anova` (SVC RBF + SelectKBest/ANOVA + StandardScaler) |
| Clases | `0 = WithMask`, `1 = WithoutMask` |
| Tamaño de entrada de features | imagen RGB reescalada con padding centrado a `image_size=64` |
| Features | HOG + LBP + histograma RGB (`tapabocas.modeling.features.extract_features`) |
| Salida de inferencia | clase predicha + score (`decision_function`; no probabilidad calibrada por defecto) |

El modelo se carga **una sola vez** al iniciar el servicio (no por request).

## 4. Arquitectura objetivo

### 4.1 Vista de componentes

```mermaid
flowchart LR
    U["Revisor (navegador)"]
    FE["Frontend estático<br/>index.html + JS"]
    API["API FastAPI<br/>tapabocas.api.app"]
    SVC["InferenceService<br/>(carga modelo en startup)"]
    FEAT["Feature extraction<br/>tapabocas.modeling.features"]
    MODEL[("Modelo joblib<br/>artifacts/modeling/selected_model.joblib")]
    LOG[("Logs / correcciones<br/>(archivo JSONL o stdout)")]

    U -->|Carga imagen / corrige| FE
    FE -->|POST /predict (multipart)| API
    API -->|bytes imagen| SVC
    SVC -->|extrae vector| FEAT
    SVC -->|carga una vez| MODEL
    SVC -->|predicción + score| API
    API -->|JSON respuesta| FE
    FE -->|POST /feedback (opcional)| API
    API -->|evento| LOG
```

### 4.2 Vista de despliegue (contenedor)

```mermaid
flowchart TB
    subgraph HOST["Host local / VM / servicio de contenedores"]
        subgraph DOCKER["Contenedor Docker (tapabocas-api)"]
            UV["Uvicorn :8000"]
            APP["FastAPI app"]
            MS["Modelo en memoria"]
            ST["Frontend estático /static"]
            UV --> APP --> MS
            APP --> ST
        end
        VOL[("Volumen (opcional)<br/>modelo / logs")]
    end
    USER["Usuario / Revisor"] -->|HTTP :8000| UV
    VOL -. monta .-> DOCKER
```

### 4.3 Flujo de predicción

```mermaid
sequenceDiagram
    participant U as Revisor
    participant FE as Frontend
    participant API as FastAPI
    participant S as InferenceService
    participant M as Modelo (memoria)

    U->>FE: Selecciona imagen
    FE->>API: POST /predict (multipart image)
    API->>API: Validar tipo/tamaño
    API->>S: predict(image_bytes)
    S->>S: extract_features(bytes, image_size)
    S->>M: predict / decision_function
    M-->>S: clase + score
    S-->>API: resultado
    API-->>FE: JSON {request_id, class_id, label, score}
    FE-->>U: Muestra resultado
    U->>FE: Confirma o corrige
    FE->>API: POST /feedback (request_id, predicted, corrected)
    API-->>FE: OK
```

## 5. Contrato de API (objetivo)

> Contrato propuesto; se congelará al implementar.

### `GET /health`
- **200**:
```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "svc_rbf_anova",
  "version": "0.1.0"
}
```

### `POST /predict`
- **Request:** `multipart/form-data` con campo `file` (imagen JPG/PNG).
- **200**:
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
- **Errores**:
  - `400` imagen faltante / formato no soportado / archivo vacío.
  - `413` imagen excede tamaño máximo configurado.
  - `422` parámetro inválido.
  - `500` error interno de inferencia (sin exponer trazas internas).

### `POST /feedback` (corrección humana, mínimo)
- **Request JSON**:
```json
{
  "request_id": "uuid",
  "predicted_label": "WithMask",
  "corrected_label": "WithoutMask",
  "comment": "opcional"
}
```
- **200**: `{"status":"recorded"}`.
- **Almacenamiento:** JSONL append-only en archivo de logs/feedback (configurable) o stdout estructurado. No modifica el modelo ni la predicción original.

## 6. Estructura de código propuesta

```text
src/tapabocas/
  api/
    __init__.py
    app.py            # FastAPI app, endpoints, startup
    inference.py      # InferenceService (carga joblib, predict)
    schemas.py        # modelos Pydantic request/response
    config.py         # configuración por env vars
    static/
      index.html      # frontend mínimo
      app.js
      styles.css
scripts/
  serve.py            # (opcional) entrypoint local
Dockerfile
docker-compose.yml
.dockerignore
docs/deployment/
  deploymentdoc.md            # índice/guía principal
  deployment_architecture.md  # este documento
  implementation_plan.md      # plan progresivo
  infrastructure.md           # infraestructura (al implementar)
  costs_and_maintenance.md    # costos/mantenimiento (al implementar)
```

> Nota: `src/nombre_paquete/visualization/*` quedará como documentación legada de planeación; se actualizará para apuntar a la implementación real o se marcará como histórico.

## 7. Configuración (variables de entorno)

| Variable | Default | Descripción |
|---|---:|---|
| `APP_HOST` | `0.0.0.0` | Host de escucha |
| `APP_PORT` | `8000` | Puerto |
| `MODEL_PATH` | `artifacts/modeling/selected_model.joblib` | Ruta al modelo |
| `MAX_UPLOAD_MB` | `5` | Tamaño máximo de imagen |
| `FEEDBACK_LOG_PATH` | `logs/feedback.jsonl` | Archivo de correcciones |
| `LOG_LEVEL` | `INFO` | Nivel de log |
| `CORS_ORIGINS` | `*` (solo local) | Orígenes permitidos (restringir en despliegue real) |

## 8. Requisitos no funcionales

- **Funcional:** predice correctamente para imágenes válidas; responde errores claros para inválidas.
- **Eficiencia:** modelo cargado una vez; inferencia por request solo extrae features + predice (sin reentrenar). Adecuado para CPU.
- **Escalabilidad:** API stateless; se escala con más réplicas del contenedor detrás de un balanceador. El estado compartido se limita a logs/feedback (archivo/servicio externo en producción).
- **Seguridad mínima:** no persistir imágenes; limitar tamaño; validar MIME/tipo; no exponer stack traces; CORS controlado.
- **Observabilidad:** `/health`, logs estructurados, `request_id` por predicción.
- **Reproducibilidad:** Dockerfile + versiones fijadas en `pyproject.toml`/lock; modelo versionado como artefacto.

## 9. Opciones de infraestructura (a documentar en detalle al implementar)

| Opción | Uso | Costo infra | Escalado |
|---|---|---:|---|
| Local (uvicorn) | desarrollo/pruebas | $0 | manual |
| Docker local / on-prem | demo reproducible | $0 (equipo existente) | manual |
| Cloud gratuita (Render, plan free) | demo pública / mostrar el proyecto | $0 (con limitaciones del plan free) | manual / limitado por plataforma |

**Decisión aceptada:** destino de referencia = **Docker local** (reproducible) + **1 opción cloud documentada: Render (plan gratuito, para demo/mostrar)**. Se documentará como opción sencilla y gratuita para exhibición, aclarando limitaciones (arranque en frío, suspensión por inactividad, recursos limitados, sin SLA). No se usará como entorno productivo crítico.

## 10. Decisiones aceptadas (planificación)

1. **Destino de referencia:** Docker local + 1 opción cloud documentada, gratuita y sencilla, solo para mostrar. **Cloud elegida:** Render (plan free, demo).
2. **Ubicación del servicio:** `src/tapabocas/api/` (backend + frontend estático). Se alinearán las docs legadas de `src/nombre_paquete/visualization/`.
3. **Alcance frontend:** carga + predicción + corrección humana (`POST /feedback`).

## 11. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Modelo no encontrado al arrancar | Validación en startup + health `model_loaded=false` / fallo explícito |
| Versión sklearn incompatible con joblib | Fijar dependencias; registrar versión en artefacto; prueba de carga en CI/test |
| Imágenes fuera de dominio (escenas completas, múltiples rostros) | Documentar límite (rostro principal visible); mensaje de advertencia en UI |
| Sesgo de resolución detectado en Fase 3 | Mostrar score + aviso en UI/docs; no usar para decisiones automáticas |
| Carga grande / abuso | Límite `MAX_UPLOAD_MB`, timeout, rate limit básico (evolución) |
| Rutas de docs legadas (`nombre_paquete`) | Actualizar/alinear en fase de documentación |

## 12. Criterio de aceptación (Fase 4)

- [ ] Servicio levanta con `MODEL_PATH` válido.
- [ ] `GET /health` responde OK.
- [ ] `POST /predict` recibe imagen y devuelve clase + score.
- [ ] Frontend permite cargar imagen y ver resultado.
- [ ] Corrección humana registrada.
- [ ] Docker build/run funciona.
- [ ] Pruebas API pasan.
- [ ] Docs de despliegue/infra/costos/mantenimiento completas.
