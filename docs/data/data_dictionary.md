# Diccionario de datos

El inventario `data/interim/inventory.csv` contiene ocho variables. Estas variables describen el registro y algunas características observables de su imagen asociada; no son salidas de un modelo.

| Variable | Descripción | Tipo esperado | Valores permitidos / dominio | Unidad | Origen | Ejemplo |
|---|---|---|---|---|---|---|
| `row_id` | Identificador del registro dentro del inventario y referencia posicional al registro fuente cuando el orden se conserva. | Entero | Entero no negativo; debe ser único en el inventario. | No aplica | Inventario generado en la adquisición. | `0` |
| `image_path` | Nombre o ruta relativa de la imagen dentro de la fuente. En el Parquet se encuentra también el campo `image.path`. | Cadena | Ruta/nombre no vacío; los nombres deben permitir correspondencia inequívoca. | No aplica | Metadatos de la fuente. | `1163.png` |
| `label` | Código numérico de la clase objetivo. | Entero | `0` o `1`. | No aplica | Etiqueta original del dataset. | `0` |
| `class_name` | Nombre textual de la categoría asociada a `label`. | Categórico (cadena) | `WithMask` o `WithoutMask`; debe concordar con `label`. | No aplica | Derivado de la etiqueta. | `WithMask` |
| `width_px` | Ancho original de la imagen. | Entero | Mayor que cero. | Píxeles | Lectura de metadatos de la imagen. | `36` |
| `height_px` | Alto original de la imagen. | Entero | Mayor que cero. | Píxeles | Lectura de metadatos de la imagen. | `36` |
| `mode` | Modo de color reportado por Pillow para la imagen original. | Cadena | En los registros observados: `RGB`. Otros modos deberán inspeccionarse y convertirse explícitamente si procede. | No aplica | Lectura de metadatos de la imagen. | `RGB` |
| `image_sha256` | Hash criptográfico SHA-256 del contenido de la imagen para identificar duplicados exactos. | Cadena hexadecimal | 64 caracteres hexadecimales; no vacío. | No aplica | Cálculo durante la creación del inventario. | `9b7eefd01b4ebb15...` |

## Codificación objetivo

| `label` | `class_name` | Interpretación |
|---:|---|---|
| 0 | `WithMask` | Imagen con persona utilizando tapabocas. |
| 1 | `WithoutMask` | Imagen con persona sin tapabocas. |

## Diferencia entre inventario e imagen

El Parquet tiene dos campos principales en Pandas:

- `image`: estructura anidada con `bytes` (contenido binario) y `path` (ruta/nombre original).
- `label`: etiqueta numérica.

Las características `width_px`, `height_px`, `mode` e `image_sha256` se encuentran en el inventario; no deben confundirse con columnas independientes del Parquet. El tamaño, la relación de aspecto y el modo de color son características de la imagen, mientras que `row_id`, `image_path`, `label`, `class_name` y `image_sha256` describen o identifican el registro.
