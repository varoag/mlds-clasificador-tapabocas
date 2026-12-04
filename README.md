# Clasificador de fotografías con y sin tapabocas

Proyecto académico MLDS M6. Esta entrega cubre la **Fase 2: definición de datos, análisis exploratorio (EDA) y preprocesamiento**. No entrena modelos ni implementa una aplicación.

## Estructura de datos esperada

Coloque los archivos originales proporcionados por el proyecto en:

```text
data/raw/train.parquet
data/interim/inventory.csv
```

`train.parquet` contiene una columna estructurada `image` (`bytes`, `path`) y una columna `label`; `inventory.csv` contiene el inventario de ocho variables documentadas en `docs/data/data_dictionary.md`.

Los datos originales no se modifican. Los análisis y derivados se escriben en `reports/` y `data/processed/`.
El archivo `data/raw/train.parquet` se almacena con Git LFS; después de clonar el repositorio, ejecuta `git lfs pull` para descargarlo.

## Instalación

Desde la raíz del repositorio:

```bash
python -m pip install -e .
python -m pip install -e ".[dev]"
```

## Ejecutar el análisis exploratorio

```bash
python scripts/eda/main.py
```

El EDA lee el inventario y el Parquet cuando ambos están disponibles. Genera tablas CSV/JSON, figuras PNG y actualiza `docs/data/data_summary.md`. Si el Parquet no existe o contiene un puntero Git LFS en lugar de los bytes reales, el script informa la limitación y conserva los análisis que pueden calcularse desde el inventario. No simula estadísticas ni fotografías.

## Ejecutar el preprocesamiento

```bash
python scripts/preprocessing/main.py
```

El flujo valida el inventario, aparta registros no válidos con su motivo, elimina duplicados exactos conservando la primera aparición estable y crea una división estratificada por clase de 70 % entrenamiento, 15 % validación y 15 % prueba. La asignación se realiza por `image_sha256`, de modo que un mismo hash no puede aparecer en más de un conjunto.

Salidas principales:

```text
data/processed/
├── clean_inventory.csv
├── removed_records.csv
├── quality_excluded_records.csv
├── duplicate_records_removed.csv
├── train.csv
├── validation.csv
├── test.csv
└── preprocessing_summary.json
```

Para exportar opcionalmente las imágenes transformadas (RGB, tamaño configurable y píxeles en PNG):

```bash
python scripts/preprocessing/main.py --export-images --image-size 128
```

Las transformaciones de `src/tapabocas/preprocessing/transformations.py` también exponen una función que devuelve un arreglo `float32` normalizado al intervalo `[0, 1]`. No se crean tensores ni se entrena una red neuronal.

## Pruebas

```bash
pytest
```

Las pruebas utilizan datos e imágenes sintéticos de pequeño tamaño exclusivamente como fixtures de software. No se mezclan con los resultados del dataset real ni se usan para documentar estadísticas del proyecto.

## Etiquetas

- `0`: `WithMask` (fotografía de persona con tapabocas).
- `1`: `WithoutMask` (fotografía de persona sin tapabocas).

## Alcance y cautelas

- No incluye entrenamiento CNN, evaluación de modelos, API, frontend ni despliegue.
- Las dimensiones cuadradas y diferencias de resolución halladas en el dataset deben considerarse al evaluar generalización. El redimensionamiento homogéneo no elimina por sí solo una correlación entre resolución y etiqueta.
- Las fotografías de una cámara móvil pueden incluir escenas completas o varios rostros. El dataset actual parece estar compuesto por recortes faciales; una aplicación futura podría requerir un detector de rostros previo al clasificador.
- La procedencia exacta/revisión del dataset de Hugging Face debe fijarse a partir de la implementación de adquisición original y registrarse antes de una reproducción de adquisición completa.

## Fuente y repositorio de referencia

Repositorio declarado por el proyecto: <https://github.com/varoag/mlds-clasificador-tapabocas>.
Fuente del dataset declarada en la planificación: Face-Mask-Detection, distribuido desde Hugging Face.

## Rúbrica y auditoría de integración

- `docs/data/rubric_traceability.md` relaciona cada requisito de la rúbrica con sus archivos y comandos de comprobación.
- `docs/INTEGRACION_FASE2.md` explica cómo integrar este paquete en la copia de GitHub sin eliminar módulos o documentación originales que no fueron parte de esta entrega.
- `IMPLEMENTACION_FASE2.md` registra las pruebas ejecutadas y las validaciones que aún deben realizarse contra los datos reales de Drive.
