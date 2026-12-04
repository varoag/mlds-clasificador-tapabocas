# Matriz de correspondencia con la rúbrica — Fase 2

La rúbrica de la Fase 2 evalúa el criterio **Preprocesamiento y Análisis Exploratorio de Datos** (10 % del proyecto) y el nivel máximo requiere código funcional, bien documentado y con buenas prácticas; definición clara y completa de los datos; y reporte completo con estadísticas descriptivas, visualizaciones y conclusiones.

| Requisito de la rúbrica | Evidencia en el repositorio | Cómo verificar |
|---|---|---|
| Código funcional de análisis exploratorio | `src/tapabocas/eda/dataset_analysis.py`, `image_analysis.py`, `data_quality.py` | `python scripts/eda/main.py` |
| Código funcional de preprocesamiento | `src/tapabocas/preprocessing/cleaning.py`, `transformations.py`, `dataset_split.py` | `python scripts/preprocessing/main.py` |
| Limpieza y validación de datos | `cleaning.py`; salidas `quality_excluded_records.csv`, `duplicate_records_removed.csv`, `removed_records.csv` | Inspeccionar salidas en `data/processed/` |
| Manejo de valores faltantes | `data_quality.py`; `reports/tables/missing_values.csv`; figura `missing_values.png` | Ejecutar EDA y revisar el reporte de calidad |
| Transformación de datos e imágenes | `transformations.py`: RGB, redimensionamiento, padding configurable y normalización `[0, 1]` | Pruebas `tests/test_preprocessing.py`; exportación opcional `--export-images` |
| Buenas prácticas y documentación del código | módulos separados, docstrings, type hints, rutas `pathlib`, CLI y configuración `pyproject.toml` | `pytest`; inspección de módulos |
| Definición clara y completa de datos, formatos y variables | `docs/data/data_definition.md` y `docs/data/data_dictionary.md` | Revisar ocho variables y formato Parquet/CSV |
| Reporte con estadísticas descriptivas | `docs/data/data_summary.md`; `reports/tables/descriptive_statistics.csv`, distribución y resolución | `python scripts/eda/main.py` |
| Visualizaciones significativas | `reports/figures/` con figuras de clases, dimensiones, aspecto, color, duplicados, faltantes, resolución y muestras | Ver archivos PNG generados por EDA |
| Conclusiones y recomendaciones | secciones 8 y 9 de `docs/data/data_summary.md` | Revisar hallazgos, riesgos y siguientes fases |
| Reproducibilidad | semilla predeterminada 42; split estratificado por SHA-256; pruebas automatizadas | Repetir preprocesamiento y comprobar hashes disjuntos |

## Criterio de aceptación técnica

La entrega se considera verificada en código cuando:

1. `python -m pip install -e .` finaliza correctamente en un entorno con acceso a los índices de paquetes.
2. `pytest` finaliza sin fallos.
3. `python scripts/eda/main.py` genera tablas, figuras y actualiza el resumen desde los archivos reales.
4. `python scripts/preprocessing/main.py` genera inventario limpio, exclusiones trazables y particiones 70/15/15 por grupos SHA-256.
5. Ningún hash aparece en más de una partición.

La validación de integración de esta entrega utiliza fixtures pequeños para probar el software. La ejecución contra los archivos reales de Drive debe repetirse en el entorno del proyecto antes de presentar la entrega académica.
