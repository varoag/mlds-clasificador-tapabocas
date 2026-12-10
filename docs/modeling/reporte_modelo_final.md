# Reporte del modelo final

## Modelo seleccionado: svc_rbf_anova

La selección se hizo exclusivamente con F1 macro de validation. El modelo final se volvió a ajustar con train + validation y se evaluó una sola vez en test.

## Métricas finales en test

| Métrica | Valor |
|---|---|
| n | 1503 |
| accuracy | 0.9894 |
| balanced_accuracy | 0.9894 |
| precision_macro | 0.9894 |
| recall_macro | 0.9894 |
| f1_macro | 0.9894 |
| f1_weighted | 0.9894 |

## Matriz de confusión

Filas: etiqueta real; columnas: predicción. Orden de etiquetas: `0=WithMask`, `1=WithoutMask`.

```text
[[743, 5], [11, 744]]
```
## Características seleccionadas

Se conservaron 256 características. Primeras 30: hog_0001, hog_0037, hog_0160, hog_0196, hog_0231, hog_0232, hog_0319, hog_0320, hog_0346, hog_0347, hog_0353, hog_0354, hog_0384, hog_0385, hog_0388, hog_0389, hog_0419, hog_0420, hog_0426, hog_0427, hog_0453, hog_0454, hog_0553, hog_0554, hog_0580, hog_0581, hog_0587, hog_0588, hog_0603, hog_0606

## Desempeño por resolución original

Este análisis es diagnóstico y no incorpora la resolución original como predictor.

| resolution_group | n | accuracy | balanced_accuracy | f1_macro |
|---|---|---|---|---|
| <64 | 1 | 1.0000 | 1.0000 | 1.0000 |
| 64-127 | 751 | 0.9880 | 0.9940 | 0.6508 |
| 128-191 | 5 | 0.6000 | 0.6000 | 0.3750 |
| 224-319 | 746 | 0.9933 | 0.9933 | 0.4983 |

## Limitaciones e interpretación

El EDA previo identificó una diferencia fuerte de resolución por clase. Por tanto, el rendimiento global debe leerse junto con la tabla por rangos. Si faltan subgrupos o tienen pocas observaciones, sus métricas son inestables. La separación por hash evita duplicados exactos entre particiones, pero no garantiza independencia por identidad de persona, cámara o fuente.
El resultado no demuestra detección de rostros en fotografías completas ni generalización fuera del conjunto de origen.

## Configuración reproducible

`image_size=64`, `top_k=256`, `seed=42`. Predicciones, métricas completas y características seleccionadas se guardan en `reports/modeling/`.
