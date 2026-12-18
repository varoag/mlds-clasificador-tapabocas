# Informe de salida del proyecto · Clasificador de fotografías con y sin tapabocas

**Curso** · Metodologías Ágiles para el Desarrollo de Proyectos de Machine Learning (MLDS M6)
**Fecha de corte** · 17 de diciembre de 2026
**Versión evaluada** · [Entrega de la Fase 4 en `master` · `b4f47206`](https://github.com/varoag/mlds-clasificador-tapabocas/commit/b4f47206281513824f34006402dce0d1ccf3be79)

## Resumen ejecutivo

Se desarrolló un prototipo que clasifica fotografías con un rostro principal visible para que un revisor pueda atender primero aquellas en las que la persona aparece sin tapabocas. En la prueba reservada, el modelo identificó **744 de las 755 fotografías sin tapabocas** y marcó por error cinco fotografías con tapabocas. Once casos de interés quedaron fuera de la selección prioritaria.

El clasificador superó las metas de sensibilidad, precisión y F1 macro definidas al inicio. La entrega incluye el modelo entrenado, una API, una interfaz para consultar y corregir predicciones y una guía de despliegue. La aceptación operativa queda pendiente de medir si la asistencia reduce el tiempo de revisión sin aumentar las omisiones finales.

## Resultados del proyecto

### Entregables por fase

| Fase                           | Resultado                                                                                                                                     | Evidencia                                                                                                                                                                                                                                                                                                                             |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Entendimiento del problema  | Se definió la fotografía como unidad de análisis y se identificó el error más costoso para el revisor, omitir una imagen sin tapabocas.  | [Marco del proyecto](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/docs/business_understanding/project_charter.md)                                                                                                                                                               |
| 2. Adquisición y preparación | Se verificaron las imágenes de Face-Mask-Detection, se documentaron las exclusiones y se generaron particiones estratificadas reproducibles. | [Análisis exploratorio](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/docs/data/data_summary.md) y [resumen de preparación](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/data/processed/preprocessing_summary.json)      |
| 3. Modelamiento                | Se compararon tres alternativas y se conservó el modelo con mayor F1 macro en validación.                                                   | [Comparación de modelos](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/reports/modeling/model_comparison.csv) y [modelo entrenado](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/artifacts/modeling/selected_model.joblib) |
| 4. Despliegue                  | Se integraron la inferencia con FastAPI, la interfaz web, el registro de correcciones y la configuración de Docker Compose.                  | [Guía de despliegue](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/docs/deployment/deploymentdoc.md) y [pruebas de API](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/tests/test_api.py)                                   |

### Del inventario a la prueba reservada

Las 11.792 imágenes del inventario se pudieron leer y tenían etiquetas válidas. El preprocesamiento excluyó 1.754 registros por reglas de calidad y retiró 18 duplicados exactos. La distinción importa porque una imagen legible puede incumplir una regla de trazabilidad, como compartir una ruta con otro archivo de contenido distinto.

| Partición           |   Con tapabocas |   Sin tapabocas |            Total |
| -------------------- | --------------: | --------------: | ---------------: |
| Entrenamiento (70 %) |           3.492 |           3.522 |            7.014 |
| Validación (15 %)   |             748 |             755 |            1.503 |
| Prueba (15 %)        |             748 |             755 |            1.503 |
| **Total**      | **4.988** | **5.032** | **10.020** |

La división usó la semilla 42. Las tres particiones tienen conjuntos disjuntos de huellas SHA-256. Este control descarta copias idénticas entre particiones, aunque una misma persona o imágenes visualmente similares podrían aparecer en más de una.

### Selección del modelo y comparación con la línea base

El plan inicial contemplaba una red preentrenada. La implementación final comparó dos modelos clásicos con una referencia que siempre predice la clase mayoritaria, `WithoutMask`. El modelo seleccionado, `svc_rbf_anova`, utiliza descriptores de contornos (HOG), textura (LBP) y color (histogramas RGB), selección de características mediante ANOVA, estandarización y una máquina de vectores de soporte con núcleo radial.

| Alternativa                                          | F1 macro en validación | F1 macro en prueba | Exactitud en prueba |
| ---------------------------------------------------- | ----------------------: | -----------------: | ------------------: |
| Línea base de clase mayoritaria                     |                  0,3344 |             0,3344 |             50,23 % |
| Bosque aleatorio con selección mediante Extra Trees |                  0,9807 |             0,9787 |             97,87 % |
| **SVC con núcleo radial y ANOVA**             |        **0,9854** |   **0,9894** |   **98,94 %** |

La línea base enviaría las 1.503 fotografías a revisión prioritaria. Aunque así recuperaría todos los casos sin tapabocas, el revisor tendría que revisar el lote completo. El SVC habría seleccionado **749 de 1.503 fotografías (49,83 %)**, de las cuales 744 correspondían a la clase de interés. Esta simulación describe el tamaño de la selección inicial. El ahorro de tiempo depende de cómo se revisen las demás fotografías.

### Errores y criterios de aceptación

La [matriz de confusión de prueba](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/reports/modeling/metrics.json) registra 1.487 aciertos y 16 errores. Las filas corresponden a la etiqueta real y las columnas a la predicción.

| Clase real      | Predicción con tapabocas | Predicción sin tapabocas |           Total |
| --------------- | ------------------------: | ------------------------: | --------------: |
| Con tapabocas   |                       743 |                         5 |             748 |
| Sin tapabocas   |                        11 |                       744 |             755 |
| **Total** |             **754** |             **749** | **1.503** |

| Criterio del proyecto           | Meta inicial                                                                       | Resultado                                 | Estado              |
| ------------------------------- | ---------------------------------------------------------------------------------- | ----------------------------------------- | ------------------- |
| Carga del inventario            | 11.792 imágenes válidas y dos clases                                             | 5.883 con tapabocas y 5.909 sin tapabocas | Cumplido            |
| Sensibilidad de `WithoutMask` | ≥ 90 %                                                                            | 744 / 755 = 98,54 %                       | Cumplido            |
| Precisión de `WithoutMask`   | ≥ 85 %                                                                            | 744 / 749 = 99,33 %                       | Cumplido            |
| F1 macro                        | ≥ 0,85 y superior a la línea base                                                | 0,9894 frente a 0,3344                    | Cumplido            |
| Utilidad operativa              | Reducir al menos 20 % los minutos por 100 fotos sin aumentar las omisiones finales | Sin medición comparativa con revisores   | Pendiente de piloto |

### Entrega técnica y mantenimiento

La aplicación carga el modelo al iniciar. La interfaz permite enviar una fotografía a `POST /predict` y registrar una corrección mediante `POST /feedback`. La aplicación guarda las correcciones en `logs/feedback.jsonl` y prescinde de conservar las fotografías enviadas. El valor de decisión del SVC indica de qué lado de la frontera se encuentra el ejemplo. No equivale a una probabilidad calibrada.

Para comprobar una instalación desde la raíz del repositorio, con Docker Compose disponible, ejecutar el siguiente comando en una terminal.

```bash
docker compose up --build
```

En una segunda terminal de PowerShell, consultar el estado y enviar la imagen de ejemplo.

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe -F "file=@data/example/example_image.jpg" http://127.0.0.1:8000/predict
```

Antes de la demostración, verificar que `model_loaded` sea `true`, que la interfaz en [localhost](http://127.0.0.1:8000/) cargue sus estilos y controles, y que la corrección quede registrada con el identificador de la predicción. Un HTTP 200 de salud también puede corresponder a un servicio degradado.

La entrega incorpora el [ajuste de empaquetado de la interfaz](https://github.com/varoag/mlds-clasificador-tapabocas/commit/e74d14ff) y la [imagen de ejemplo](https://github.com/varoag/mlds-clasificador-tapabocas/commit/d6cb199c). La validación integral del contenedor y la medición de latencia bajo concurrencia quedan como verificaciones antes de ampliar el uso.

La [infraestructura de referencia](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/docs/deployment/infrastructure.md) utiliza CPU y una instancia local. El [plan de costos y mantenimiento](https://github.com/varoag/mlds-clasificador-tapabocas/blob/b4f47206281513824f34006402dce0d1ccf3be79/docs/deployment/costs_and_maintenance.md) estima un costo incremental de infraestructura de USD 0 para la demostración en equipos disponibles. El cálculo excluye el tiempo del equipo y el consumo eléctrico. Se recomienda comprobar la salud semanalmente, revisar dependencias y respaldos cada mes y analizar trimestralmente si cambian las condiciones de captura.

## Lecciones aprendidas

1. **Separar calidad de imagen y trazabilidad.** Una ruta repetida puede corresponder a contenidos distintos. Conservar el inventario original y los motivos de exclusión permite reconstruir la muestra y revisar si las reglas descartaron casos útiles.
2. **Auditar las diferencias entre clases.** La mediana del ancho original fue de 224 píxeles con tapabocas y 105 sin tapabocas. El clasificador podría aprovechar diferencias de resolución o compresión. Conviene repetir la evaluación con resoluciones comparables y fotografías de otra fuente.
3. **Elegir métricas según el costo del error.** Los cinco falsos positivos agregan trabajo. Los once falsos negativos pueden ocultar casos relevantes. El análisis por clase ayuda a diseñar una segunda revisión de los casos que quedaron fuera de la selección inicial.
4. **Probar el paquete que recibirá el usuario.** Una instalación editable puede servir archivos estáticos ausentes en la distribución instalada. La prueba de entrega debe verificar la interfaz, el modelo y el registro de correcciones desde un entorno limpio, con las versiones de entrenamiento e inferencia documentadas.

## Impacto del proyecto

El prototipo permite ensayar una forma de ordenar el trabajo de revisión. La interfaz actual opera con una fotografía a la vez. Para evaluar el beneficio sobre lotes se propone un piloto de cuatro pasos.

1. Preparar lotes equivalentes de fotografías autorizadas con un rostro principal visible y etiquetas de referencia independientes.
2. Alternar entre revisores el orden de la revisión manual y la asistida. En la modalidad asistida, presentar primero las fotografías clasificadas como `WithoutMask` y conservar el resto para verificación.
3. Registrar minutos por cada 100 fotografías y omisiones al finalizar cada lote. Incluir el tiempo de carga, las correcciones y la verificación de los casos restantes.
4. Calcular el ahorro como `100 × (tiempo manual − tiempo asistido) / tiempo manual`. Aceptar el flujo si alcanza el 20 % y las omisiones finales no aumentan frente a la revisión manual.

La evaluación se limita a fotografías individuales. Las escenas grupales, el video, la identificación de personas, la evaluación del ajuste del tapabocas y las decisiones automáticas de acceso quedan fuera del alcance.

## Conclusiones

El proyecto entregó un flujo reproducible de preparación, comparación de modelos e inferencia. El SVC alcanzó un F1 macro de 0,9894 en la prueba reservada y superó las metas de sensibilidad y precisión para la clase prioritaria. El resultado respalda su uso en una demostración académica supervisada.
