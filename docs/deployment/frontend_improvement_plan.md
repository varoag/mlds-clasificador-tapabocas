# Plan de mejora del frontend (Fase 4)

## Objetivo
Mejorar la UI estática (`src/tapabocas/api/static/`) para que un usuario pueda usar la API sin herramientas externas, con un flujo claro en 3 pasos:

1. **Cargar imagen y enviarla**
2. **Ver resultado de la predicción**
3. **Enviar corrección (feedback) si es necesario**

Sin cambios en el backend.

## Estado actual
El frontend existente ya permite:
- seleccionar imagen y previsualizarla,
- enviar `POST /predict`,
- mostrar resultado,
- enviar `POST /feedback`.

Faltan mejoras de claridad/UX (estados, validaciones, guía visual, manejo de errores y flujo más explícito).

## Componentes UI propuestos

### 1. Carga de imagen
- Selector de archivo + soporte drag & drop.
- Vista previa de imagen.
- Texto de ayuda (formatos permitidos y límite de tamaño).
- Botones: `Clasificar` y `Limpiar`.
- Validaciones cliente: archivo presente, tipo imagen, tamaño máximo.
- Estado de carga: botón deshabilitado y mensaje “Clasificando...”.

### 2. Resultado de predicción
- Estados: vacío / cargando / éxito / error.
- Datos mostrados en éxito: `label`, `class_id`, `score`, `score_type`, `model_name`, `image_size`, `request_id`.
- Mensaje de interpretación del score (`decision_function`, no probabilidad calibrada).
- Errores de API mostrados en lenguaje claro.

### 3. Corrección humana (feedback)
- Bloque deshabilitado hasta que exista predicción.
- Campos: etiqueta correcta, comentario opcional, botón enviar.
- Preselección por defecto de la etiqueta opuesta a la predicha.
- Envío a `POST /feedback` y confirmación visual.
- No borra el resultado actual.

### 4. Soporte
- Header con aviso de prototipo académico.
- Indicador de estado del servicio (`GET /health`) al cargar la página.
- Mensajes accesibles (`aria-live`).

## Flujo de interacción
1. Usuario abre la UI (se consulta `/health`).
2. Usuario carga imagen (preview local).
3. Usuario pulsa `Clasificar` (POST `/predict`).
4. UI muestra resultado y habilita feedback.
5. Si aplica, usuario envía corrección (POST `/feedback`).
6. UI confirma registro.

## Plan de implementación

### Paso A — Estructura HTML
- Reorganizar `index.html` en 3 paneles claros (carga, resultado, feedback).
- Agregar dropzone, botón limpiar, área de estado y contenedor de health.

### Paso B — Lógica JS
- Refactorizar `app.js` por estados (`idle`, `selected`, `loading`, `success`, `error`).
- Centralizar render de estados y manejo de errores (`detail` de la API).
- Añadir validaciones cliente, reset y consulta inicial a `/health`.

### Paso C — Estilos
- Actualizar `styles.css` para layout más claro, badges, estados, responsive y drag/drop.

### Paso D — Verificación
- `python -m pytest -q`
- Smoke test con TestClient/uvicorn: `/`, `/health`, `/predict`, `/feedback`.
- Verificación manual en navegador (Docker Compose ya corriendo): cargar `data/example/example_image.jpg`, predecir, enviar feedback.

## Criterios de aceptación
- Flujo completo usable solo desde la UI.
- Estados de carga/error/éxito visibles.
- Resultado muestra metadatos clave incluyendo `request_id`.
- Feedback se habilita solo tras una predicción válida y confirma registro.
- Sin cambios en endpoints ni en backend.
