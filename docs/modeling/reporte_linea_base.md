# Reporte de línea base y comparación de modelos

## Diseño de comparación

La línea base es `DummyClassifier(strategy=prior)`. Los clasificadores visuales son SVC RBF y Random Forest. La selección del candidato se realiza con F1 macro en validation; test se reserva para la evaluación final.

## Resultados en validación

| model | accuracy | balanced_accuracy | precision_macro | recall_macro | f1_macro |
|---|---|---|---|---|---|
| baseline_dummy_prior | 0.5023 | 0.5000 | 0.2512 | 0.5000 | 0.3344 |
| svc_rbf_anova | 0.9854 | 0.9854 | 0.9854 | 0.9854 | 0.9854 |
| random_forest_extratrees_selection | 0.9807 | 0.9808 | 0.9810 | 0.9808 | 0.9807 |

## Resultados en prueba

| model | accuracy | balanced_accuracy | precision_macro | recall_macro | f1_macro |
|---|---|---|---|---|---|
| baseline_dummy_prior | 0.5023 | 0.5000 | 0.2512 | 0.5000 | 0.3344 |
| svc_rbf_anova | 0.9894 | 0.9894 | 0.9894 | 0.9894 | 0.9894 |
| random_forest_extratrees_selection | 0.9787 | 0.9788 | 0.9791 | 0.9788 | 0.9787 |

## Interpretación

El candidato seleccionado por validation fue **svc_rbf_anova**. La prueba final se reporta para comparación y no se utiliza para cambiar esta selección.
La línea base es un punto de referencia, no un modelo de uso. Un modelo visual debería superarla de forma consistente, especialmente en balanced accuracy y F1 macro.

## Reproducibilidad

Configuración: `image_size=64`, `top_k=256`, `seed=42`. Ver `reports/modeling/metrics.json` para métricas completas y matrices de confusión.
