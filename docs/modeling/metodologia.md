# Metodología de extracción de características y modelamiento

## 1. Objetivo

Clasificar imágenes faciales en `WithMask` (0) y `WithoutMask` (1) usando descriptores visuales reproducibles y comparar modelos supervisados contra una referencia simple.

## 2. Entrada y control de integridad

La fuente binaria es `data/raw/train.parquet`, cuya columna `image` contiene `bytes` y `path`. Las particiones `train.csv`, `validation.csv` y `test.csv` se generan a partir del flujo de preprocesamiento del conjunto de datos. La unión se realiza por SHA-256 recalculado desde los bytes, no por índice ni por orden de filas. El script comprueba que:

- cada hash requerido exista en el Parquet;
- la etiqueta del Parquet coincida con la del inventario;
- no haya hashes duplicados dentro de una partición ni compartidos entre particiones;
- ambas clases estén representadas en entrenamiento.

## 3. Preprocesamiento para modelamiento

Cada imagen se convierte a RGB y se adapta a un lienzo cuadrado configurable (64 píxeles por defecto) mediante `Pillow` con padding centrado para conservar la relación de aspecto. Se usa una representación en escala de grises para HOG y LBP, y RGB para histogramas de color. Los descriptores se normalizan para que su escala sea comparable.

La resolución original no se agrega al vector de predictores. Esta decisión es deliberada: el análisis exploratorio disponible mostró diferencias fuertes de resolución entre categorías, por lo que introducir ancho/alto facilitaría una regla espuria en vez de aprender rasgos de la imagen.

## 4. Extracción de características

| Descriptor | Qué representa | Motivo de uso | Cautela |
|---|---|---|---|
| HOG (Histogram of Oriented Gradients) | Distribución local de orientaciones de gradiente y estructura de bordes. | Captura contornos y formas locales, relevantes para la región de nariz y boca. | Sensible a pose, iluminación, alineación y resolución efectiva. |
| LBP (Local Binary Patterns) | Histograma de patrones locales de intensidad. | Resume textura local con bajo costo computacional. | Puede variar por ruido, iluminación y calidad de compresión. |
| Histogramas RGB | Distribución de intensidades por canal. | Aporta información cromática complementaria. | No representa espacialidad; puede aprender sesgos de iluminación o fuente. |

Los tres bloques se concatenan en un único vector. La implementación no requiere `scikit-image`; se apoya en NumPy y Pillow, que forman parte del entorno del proyecto.

## 5. Selección de características

Se comparan dos procedimientos, ajustados exclusivamente con el conjunto de entrenamiento de cada ajuste:

1. **Filtro univariante ANOVA (`SelectKBest(f_classif)`)**: conserva las `k` características con mayor asociación univariante con la etiqueta. Se usa antes de SVC. Es simple e interpretable a nivel de puntuación, aunque puede ignorar interacciones entre descriptores.
2. **Selección embebida (`SelectFromModel(ExtraTreesClassifier)`)**: utiliza importancia de variables de un ensamble de árboles para seleccionar hasta `k` características antes del Random Forest final. Puede capturar relaciones no lineales, pero su selección depende del estimador y de la muestra.

El número `k` se configura por CLI; el valor por defecto es 256 y se limita automáticamente al número disponible de características.

## 6. Modelos y línea base

- **Referencia**: `DummyClassifier(strategy="prior")`, que predice según las proporciones de clase aprendidas. Establece el rendimiento que debe superar un clasificador útil sin explotar rasgos visuales.
- **Modelo A — SVC RBF**: kernel radial, `C=10`, ponderación balanceada por clase; usa StandardScaler y `SelectKBest`.
- **Modelo B — Random Forest**: 350 árboles, `max_features="sqrt"`, hojas mínimas de tamaño 2 y ponderación balanceada; usa selección embebida ExtraTrees.

Los hiperparámetros son una configuración inicial reproducible, no una afirmación de óptimo global. Se pueden ampliar experimentos posteriores sin cambiar el conjunto de prueba.

## 7. Protocolo sin fuga de información

Los dos clasificadores se ajustan con `train` y se comparan con `validation`. La elección del modelo final se hace por **F1 macro** de validación; balanced accuracy se usa como desempate. Después de elegir, se ajustan los modelos candidatos sobre `train + validation` y se evalúan sobre `test`. La prueba no interviene en la selección ni en el ajuste de hiperparámetros.

Se reportan accuracy, balanced accuracy, precisión, recall y F1 macro, además de precisión/recall/F1 por clase y matriz de confusión. La línea base se reporta en las mismas particiones.

## 8. Diagnóstico del sesgo de resolución

El análisis exploratorio disponible reporta una marcada diferencia de resolución por clase. Por ese motivo, el informe final desglosa las métricas del test en rangos `<64`, `64–127`, `128–191`, `192–223`, `224–319` y `>=320` píxeles, cuando `width_px` existe. Estos resultados deben interpretarse junto con el tamaño de cada subgrupo; las métricas de grupos pequeños son inestables.

No se afirma causalidad por el solo hecho de observar diferencias por rango. Si el desempeño cae en ciertos rangos, se debe investigar calidad de imagen, dominio de origen, compresión y muestreo. Un paso adicional recomendado es un experimento de control que iguale artificialmente la distribución de resolución por clase o compare un clasificador que reciba solo información de calidad/resolución, manteniendo el test reservado.

## 9. Limitaciones

- HOG/LBP/histogramas son descriptores clásicos; no sustituyen una CNN ni un detector facial.
- La evaluación depende de que las particiones y el Parquet correspondan exactamente al mismo snapshot.
- La separación por hash evita duplicados binarios entre particiones, pero no garantiza independencia por persona, sesión, cámara o fuente.
- No se puede afirmar generalización a fotografías completas de teléfonos si el dataset contiene principalmente recortes faciales.
- La revisión y licencia del dataset deben quedar documentadas según la fuente de adquisición original.
