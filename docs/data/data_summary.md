# Resumen del análisis exploratorio de datos

> Este documento se genera mediante `python scripts/eda/main.py`. Las cifras reflejan los archivos fuente encontrados en esta ejecución.

## 1. Resumen ejecutivo

El inventario contiene **11,792 registros**. Se identificaron 5,883 imágenes WithMask (49.89 %) y 5,909 imágenes WithoutMask (50.11 %).

## 2. Distribución de clases

| Clase | Registros | Porcentaje |
|---|---:|---:|
| WithMask | 5,883 | 49.89 % |
| WithoutMask | 5,909 | 50.11 % |

![Distribución de clases](../../reports/figures/class_distribution.png)

## 3. Estadísticas de dimensiones

| scope       | variable     | count | mean    | median | std    | min  | max   |
| ----------- | ------------ | ----- | ------- | ------ | ------ | ---- | ----- |
| all         | width_px     | 11792 | 152.861 | 115.0  | 62.881 | 25.0 | 563.0 |
| all         | height_px    | 11792 | 152.861 | 115.0  | 62.881 | 25.0 | 563.0 |
| all         | aspect_ratio | 11792 | 1.0     | 1.0    | 0.0    | 1.0  | 1.0   |
| WithMask    | width_px     | 5883  | 201.308 | 224.0  | 55.982 | 25.0 | 563.0 |
| WithMask    | height_px    | 5883  | 201.308 | 224.0  | 55.982 | 25.0 | 563.0 |
| WithMask    | aspect_ratio | 5883  | 1.0     | 1.0    | 0.0    | 1.0  | 1.0   |
| WithoutMask | width_px     | 5909  | 104.627 | 105.0  | 10.346 | 26.0 | 156.0 |
| WithoutMask | height_px    | 5909  | 104.627 | 105.0  | 10.346 | 26.0 | 156.0 |
| WithoutMask | aspect_ratio | 5909  | 1.0     | 1.0    | 0.0    | 1.0  | 1.0   |

![Distribución de dimensiones](../../reports/figures/image_dimensions_distribution.png)

![Proporción de aspecto](../../reports/figures/image_aspect_ratio.png)

## 4. Distribución por rangos de resolución

| resolution_range | WithMask | WithoutMask |
| ---------------- | -------- | ----------- |
| Menos de 64      | 423      | 29          |
| 64 a 127         | 397      | 5826        |
| 128 a 191        | 67       | 54          |
| 192 a 223        | 0        | 0           |
| 224 a 319        | 4993     | 0           |
| 320 o más        | 3        | 0           |

![Rangos de resolución](../../reports/figures/resolution_distribution.png)

## 5. Modos de color

Los conteos por modo se guardan en `reports/tables/color_modes.csv` y la figura en `reports/figures/image_color_modes.png`.

## 6. Calidad, faltantes y duplicados

- Registros: 11,792.
- Etiquetas inválidas: 0.
- Inconsistencias etiqueta/clase: 0.
- Dimensiones inválidas: 0.
- SHA-256 inválidos o faltantes: 0.
- Rutas vacías: 0.
- Grupos hash repetidos: 131.
- Registros en grupos duplicados: 304.
- Registros adicionales por duplicidad: 173.
- Grupos hash con conflicto de etiqueta: 0.

![Valores faltantes](../../reports/figures/missing_values.png)

![Frecuencia de duplicados](../../reports/figures/duplicate_hashes.png)

## 7. Integridad de las imágenes binarias

- Total inspeccionado: 11,792.
- Imágenes válidas: 11,792.
- Imágenes inválidas: 0.
- Formatos: `{'PNG': 11792}`.
- Modos: `{'RGB': 11792}`.
- La comparación de ruta/etiqueta/dimensiones y SHA-256 se encuentra en `reports/tables/parquet_inventory_alignment.json`.

![Muestras reales](../../reports/figures/image_samples.png)

## 8. Hallazgos e implicaciones

Interprete la diferencia entre clases y resolución como posible asociación espuria. La distribución global de clases no garantiza que las condiciones visuales estén balanceadas.
Conserve las imágenes originales y evalúe las métricas por subgrupos de resolución en fases posteriores.
Si el escenario final recibe fotografías móviles completas, podría requerirse detección de rostros antes de clasificar.

## 9. Archivos derivados

Las tablas CSV/JSON están en `reports/tables/`; las figuras PNG, en `reports/figures/`.
