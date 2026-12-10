# Matriz de trazabilidad técnica del modelamiento

Esta matriz relaciona las capacidades previstas para el módulo con los componentes de software que las implementan y las verificaciones necesarias para comprobar su funcionamiento con datos reales.

| Capacidad del módulo | Implementación disponible | Verificación técnica requerida |
|---|---|---|
| Extracción de características y modelamiento reproducibles | `features.py`, `pipelines.py`, `dataset.py`, `main.py`; type hints, docstrings, CLI y validaciones | Ejecutar el flujo completo; revisar logs y archivos generados; ejecutar `pytest`. |
| Uso justificado de distintas técnicas de extracción y selección | HOG, LBP, histogramas RGB; `SelectKBest(f_classif)` y selección embebida `SelectFromModel(ExtraTreesClassifier)`; justificación en `metodologia.md` | Revisar `selected_features.csv` y registrar la configuración utilizada en la ejecución real. |
| Comparación frente a una línea base | `reporting.py` genera `reporte_linea_base.md` con Dummy, SVC y Random Forest en validación y prueba | Ejecutar el flujo y revisar `docs/modeling/reporte_linea_base.md`, `model_comparison.csv` y `metrics.json`. |
| Evaluación e interpretación del modelo seleccionado | `reporting.py` genera `reporte_modelo_final.md`, con selección por validación, métricas de test, matriz de confusión y análisis por resolución | Ejecutar el flujo y revisar que el informe contenga métricas calculadas a partir de las predicciones reales y que sus conclusiones sean coherentes con los resultados. |

## Estado de verificación

El módulo contiene el diseño y la implementación del flujo, pero su validación con datos reales está pendiente. Los informes con resultados solo se generan al ejecutar el proceso sobre el Parquet y las particiones reales. Las pruebas sintéticas permiten comprobar componentes del software, pero no permiten inferir el rendimiento del modelo sobre el conjunto de datos del proyecto.
