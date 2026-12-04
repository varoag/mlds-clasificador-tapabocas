# Definición de los datos

## Identificación

- **Proyecto:** Clasificador de fotografías con y sin tapabocas.
- **Dataset declarado:** Face-Mask-Detection.
- **Fuente declarada:** Hugging Face.
- **Uso:** clasificación binaria de fotografías faciales según el uso de tapabocas.
- **Unidad de observación:** una imagen asociada a una etiqueta.
- **Formato fuente:** archivo Apache Parquet (`data/raw/train.parquet`) con una estructura anidada `image` (`bytes`, `path`) y una columna `label`.
- **Inventario:** CSV (`data/interim/inventory.csv`) con ocho variables de metadatos.

La identificación exacta del repositorio/dataset ID en Hugging Face, la versión o commit de descarga y la licencia deben registrarse desde el código de adquisición original y los metadatos de la fuente. No se infieren en este documento porque no están disponibles en la evidencia recibida.

## Etiquetas

| Valor | Clase | Descripción |
|---:|---|---|
| 0 | `WithMask` | Persona que aparece utilizando tapabocas. |
| 1 | `WithoutMask` | Persona que aparece sin tapabocas. |

## Estructura de archivos

```text
data/
├── raw/
│   └── train.parquet       # Fuente binaria original; no modificar
├── interim/
│   └── inventory.csv       # Inventario de metadatos original
└── processed/
    ├── clean_inventory.csv
    ├── removed_records.csv
    ├── quality_excluded_records.csv
    ├── duplicate_records_removed.csv
    ├── train.csv
    ├── validation.csv
    ├── test.csv
    └── preprocessing_summary.json
```

Los archivos procesados se generan mediante `scripts/preprocessing/main.py`. Las fotografías originales se mantienen en `data/raw/`; los CSV procesados conservan referencias (`image_path`) y metadatos, por lo que no duplican físicamente las imágenes de forma predeterminada.

## Organización de resultados

- `reports/figures/`: visualizaciones generadas por el EDA.
- `reports/tables/`: tablas estadísticas, calidad y duplicados.
- `docs/data/`: definición, diccionario y resumen de resultados.
- `src/tapabocas/eda/`: lógica reutilizable del análisis.
- `src/tapabocas/preprocessing/`: limpieza, transformaciones y división.
- `scripts/eda/main.py`: orquestación del EDA.
- `scripts/preprocessing/main.py`: orquestación del preprocesamiento.

## Adquisición

El proyecto declara el uso de Face-Mask-Detection distribuido desde Hugging Face. La lógica de adquisición debe conservarse en `src/tapabocas/database/acquisition.py`. Para reproducibilidad completa, ese módulo debe registrar el identificador exacto de la fuente, la revisión descargada, fecha de adquisición, licencia y checksum de los artefactos.

## Limpieza y control de calidad

El preprocesamiento aplica las siguientes reglas, con registro explícito de cada exclusión:

1. Verificar presencia de las ocho variables esperadas.
2. Excluir filas con campos obligatorios vacíos, etiquetas no válidas, correspondencia inconsistente entre `label` y `class_name`, dimensiones no positivas o hash ausente/no válido.
3. Identificar hashes repetidos. Cuando todas las apariciones tienen la misma etiqueta, conservar la primera aparición estable y registrar las restantes como duplicados removidos.
4. Si un mismo hash aparece con etiquetas diferentes, excluir todas las apariciones de ese grupo para revisión; no decidir una etiqueta automáticamente.
5. Mantener intactos el Parquet y el inventario originales.
6. Dividir los registros depurados por grupos de SHA-256, preservando la distribución de clases, para evitar fuga de información entre entrenamiento, validación y prueba.

## Transformaciones

Las funciones de transformación permiten abrir imágenes desde bytes, objetos PIL o rutas; convertir a RGB; redimensionar a un tamaño configurable; conservar la relación de aspecto mediante ajuste con padding cuando se solicita; y producir arreglos `float32` normalizados a `[0, 1]`.

La exportación física de imágenes procesadas es opcional. Esta fase no genera tensores de entrenamiento ni entrena modelos.

## Limitaciones conocidas

- El dataset inspeccionado contiene fotografías cuadradas y aparentemente recortes faciales. No se ha demostrado que represente fotografías completas capturadas desde celulares.
- La resolución se distribuye de forma muy distinta entre clases; esta asociación puede inducir aprendizaje de atajos.
- La clasificación de cada rostro en una fotografía móvil podría requerir un detector de rostros anterior al clasificador. Esto queda fuera de esta fase.
