# Costos y mantenimiento — Clasificador de tapabocas

## 1. Supuestos

- Prototipo académico/demostración (no productivo crítico).
- Tráfico bajo (pocas pruebas/manual, no miles de RPS).
- Una sola instancia/réplica.
- Sin GPU (inferencia clásica en CPU: SVC + features HOG/LBP).
- Tamaño de imagen limitado (default 5 MB).
- No se almacenan imágenes; solo feedback JSONL pequeño.
- Modelo cargado en memoria al iniciar (~artefacto 2.3 MB + overhead de proceso Python).

## 2. Opciones de despliegue y costo estimado

| Opción | Costo infraestructura | Costo operativo | Cuándo usarla |
|---|---:|---:|---|
| **Local (uvicorn)** | $0 | Tiempo del desarrollador | Desarrollo y pruebas |
| **Docker local / on-prem** | $0 incremental (equipo existente) | Tiempo de operación + energía | Demo reproducible, laboratorio, aula |
| **Render Web Service (Free)** | $0 (plan free) | Tiempo de configuración/monitoreo | Demo pública para mostrar el proyecto |

### 2.1 Detalle por opción

#### Local / on-prem
- **Infra:** computadora existente.
- **Costo directo:** 0 USD de nube.
- **Costos indirectos:** electricidad, mantenimiento del equipo, tiempo de soporte.
- **Escalado:** manual (no aplica para demo).

#### Docker local
- Igual a local, con mayor reproducibilidad.
- Requiere Docker Desktop/Engine instalado.

#### Render (Free) — demo
- **Costo plan:** $0/mes en plan free.
- **Límites/consideraciones (importantes):**
  - Suspensión por inactividad (cold start al recibir tráfico).
  - Recursos limitados (CPU/RAM) para la instancia.
  - Sin SLA; no recomendado para operación crítica.
  - Filesystem efímero: `logs/feedback.jsonl` puede perderse al redeploy/restart.
- **Uso recomendado:** mostrar funcionamiento del proyecto a revisores/profesor.

## 3. Drivers de costo (si se escalara)

Aunque la demo es gratuita, los drivers de costo en un escenario real serían:

| Driver | Impacto | Cómo controlarlo |
|---|---|---|
| CPU por inferencia | Mayor costo con más requests | Limitar tamaño imagen, escalar horizontalmente, optimizar features |
| RAM por réplica | Cada réplica carga el modelo | 1 réplica en demo; ajustar tamaño instancia |
| Almacenamiento de logs/feedback | Bajo en demo | Rotación de logs, almacenamiento externo |
| Transferencia de red | Sube con tráfico/imágenes grandes | Límite de upload, compresión, CDN si aplica |
| Monitoreo/alertas | Costo de herramientas externas | Iniciar con logs + healthcheck |
| Tiempo de ingeniería | Actualizaciones y soporte | Automatizar pruebas y despliegue |

## 4. Estimación rápida (demo académica)

- **Costo mensual de infraestructura (demo):** **USD 0** (local/Docker local/Render free).
- **Costo de mantenimiento estimado:** horas/hombre según cambios (no hay tarifa fija de nube en la demo).

## 5. Plan de mantenimiento

### 5.1 Operación diaria/semanal (demo)
- Verificar `GET /health`.
- Revisar logs de errores 4xx/5xx.
- Probar una predicción de humo (`/predict` con imagen de ejemplo).

### 5.2 Mensual
- Actualizar dependencias (especialmente `fastapi`, `starlette`, `pillow`, `scikit-learn`) y correr `pytest -q`.
- Revisar tamaño/rotación de `logs/feedback.jsonl`.
- Validar que el modelo cargue correctamente tras actualizaciones.
- Revisar documentación si cambió el contrato API.

### 5.3 Trimestral (o ante cambios de datos)
- Evaluar si hay deriva de datos (nuevos tipos de imágenes, iluminación, cámaras).
- Revisar feedback humano acumulado para detectar errores sistemáticos.
- Reentrenar/recalibrar modelo si cambia la distribución de datos.
- Publicar nuevo artefacto con versionado y nota de compatibilidad.

### 5.4 Checklist de mantenimiento

- [ ] `/health` responde `status=ok` y `model_loaded=true`
- [ ] `POST /predict` funciona con imagen de ejemplo
- [ ] `pytest -q` en verde
- [ ] Dependencias revisadas/actualizadas
- [ ] Imagen Docker reconstruida (si aplica)
- [ ] Feedback respaldado (si hay datos valiosos)
- [ ] Versión del modelo documentada (`model_name`, fecha, métricas)
- [ ] Cambio de modelo validado antes de publicar (`MODEL_PATH`)

## 6. Versionado y reemplazo de modelo

- Mantener el artefacto en `artifacts/modeling/` con trazabilidad en git/LFS según política del repo.
- Para reemplazo seguro:
  1. Colocar nuevo `.joblib` (o nueva ruta).
  2. Configurar `MODEL_PATH`.
  3. Ejecutar pruebas (`pytest -q`) y smoke test (`/health`, `/predict`).
  4. Desplegar.
- Si el formato cambia, actualizar `inference.py` y documentación.

## 7. Respaldo y recuperación

- **Código/configuración:** respaldado en Git.
- **Modelo:** respaldado en repo/artefacto versionado.
- **Feedback:** copiar `logs/feedback.jsonl` periódicamente si se usa en demo persistente.
- **Recuperación rápida:** redeploy del contenedor + `MODEL_PATH` válido.

## 8. Riesgos operativos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Incompatibilidad sklearn/joblib | API no carga modelo | Fijar versiones y smoke test en CI/deploy |
| Render free en sleep | Primera request lenta | Documentar cold start; "warm up" manual |
| Feedback perdido en Render | Sin historial de correcciones | Exportar/almacenar externamente |
| Sesgo por dominio/resolución | Predicciones poco confiables | Aviso en UI, monitorear feedback, reentrenar |
| Carga de imágenes grandes | Consumo de CPU/RAM | `MAX_UPLOAD_MB`, validación |
