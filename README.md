# Clasificador de fotografías con y sin tapabocas

Proyecto académico MLDS M6. El repositorio cubre:

- **Fase 2**: definición de datos, análisis exploratorio (EDA) y preprocesamiento.
- **Fase 3**: extracción de características clásicas, modelado baseline/comparación y reporte de resultados.
- **Fase 4**: despliegue local/Docker con API FastAPI, frontend estático y registro de correcciones humanas.

## Estructura de datos esperada

Coloca los archivos originales en:

```text
data/raw/train.parquet
data/interim/inventory.csv
```

- `train.parquet`: columna `image` (`bytes`, `path`) y columna `label`.
- `inventory.csv`: inventario documentado en `docs/data/data_dictionary.md`.

Los datos originales no se modifican. Los derivados se escriben en `reports/` y `data/processed/`.

> `data/raw/train.parquet` está en Git LFS. Después de clonar: `git lfs pull`.

## Instalación

Desde la raíz del repositorio (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Cómo correr el proyecto

Ejecutar en este orden:

### 1) EDA

```powershell
python scripts/eda/main.py
```

Lee el inventario y el Parquet (si está disponible), genera tablas/figuras y actualiza `docs/data/data_summary.md`.

Salidas: `reports/figures/`, `reports/tables/`.

### 2) Preprocesamiento

```powershell
python scripts/preprocessing/main.py
```

Valida el inventario, excluye registros no válidos (con trazabilidad), elimina duplicados exactos por `image_sha256` y crea particiones estratificadas 70/15/15 por hash (sin fuga entre splits).

Salidas principales (`data/processed/`):

```text
clean_inventory.csv
removed_records.csv
quality_excluded_records.csv
duplicate_records_removed.csv
train.csv
validation.csv
test.csv
preprocessing_summary.json
```

Opcional (exportar imágenes transformadas a PNG):

```powershell
python scripts/preprocessing/main.py --export-images --image-size 128
```

### 3) Modelado (Fase 3)

```powershell
python scripts/modeling/main.py
```

Extrae características (HOG + LBP + histogramas RGB) desde el Parquet, entrena baseline y modelos candidatos, selecciona el mejor en validación y evalúa en test.

Salidas:

- Reportes: `reports/modeling/` (`metrics.json`, `model_comparison.csv`, `model_comparison.png`, `predictions_test.csv`, `selected_features.csv`)
- Modelo guardado: `artifacts/modeling/selected_model.joblib`
- Documentación: `docs/modeling/`

### 4) Ver una predicción del modelo (demo)

Con el modelo ya entrenado (`artifacts/modeling/selected_model.joblib`):

```powershell
# Predecir una imagen local
python scripts/modeling/predict.py --image-path ruta\a\una_imagen.jpg

# Demo rápida con una muestra del conjunto de test (índice 0-based)
python scripts/modeling/predict.py --sample-test 0
```

El script carga el modelo guardado, aplica la misma extracción de características y muestra la clase predicha (`WithMask` / `WithoutMask`).

## Despliegue (Fase 4)

El servicio de inferencia se implementa en `src/tapabocas/api/` (FastAPI + frontend estático).

### Ejecutar localmente

```powershell
python -m pip install -e ".[dev,deploy]"
uvicorn tapabocas.api.app:app --host 127.0.0.1 --port 8000
```

- UI: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/health
- OpenAPI: http://127.0.0.1:8000/docs

### Ejecutar con Docker

```powershell
docker build -t tapabocas-api .
docker run --rm -p 8000:8000 tapabocas-api
```

O con Docker Compose:

```powershell
docker compose up --build
```

### Endpoints principales

- `GET /health`: estado del servicio/modelo.
- `POST /predict`: recibe una imagen (`multipart/form-data`, campo `file`) y devuelve `class_id`, `label`, `score`, `request_id`.
- `POST /feedback`: registra una corrección humana en JSONL.

Documentación detallada:
- `docs/deployment/deploymentdoc.md`
- `docs/deployment/deployment_architecture.md`
- `docs/deployment/infrastructure.md`
- `docs/deployment/costs_and_maintenance.md`

## Pruebas

```powershell
python -m pytest -q
```

Las pruebas usan fixtures sintéticos pequeños y el artefacto local del modelo para la API; no reemplazan la ejecución con los datos reales.

## Etiquetas

- `0`: `WithMask` (con tapabocas)
- `1`: `WithoutMask` (sin tapabocas)

## Alcance y cautelas

- No incluye entrenamiento CNN ni reentrenamiento automático en producción.
- El despliegue implementado es un prototipo académico (API + frontend estático + Docker). No incluye autenticación, persistencia de imágenes ni orquestación cloud avanzada.
- El preprocesamiento actual excluye filas con `same_image_path_different_hashes` (nombres de archivo repetidos entre clases con distinto contenido) y duplicados por hash; revisa `data/processed/preprocessing_summary.json` para ver el impacto real.
- Las diferencias de resolución por clase pueden actuar como atajo espurio; el redimensionamiento no elimina por sí solo ese sesgo.
- Si el escenario real usa fotos completas de cámara, puede requerirse detección de rostros antes de clasificar.

## Fuente

- Repositorio: <https://github.com/varoag/mlds-clasificador-tapabocas>
- Dataset: Face-Mask-Detection (Hugging Face), revisión fijada en el código de adquisición.
