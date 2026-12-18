# Frontend de la capa de despliegue (histórico)

> **Estado:** documento de diseño original. La implementación real está en `src/tapabocas/api/static/`.

## Implementación real

- `src/tapabocas/api/static/index.html`: UI de carga, resultado y corrección
- `src/tapabocas/api/static/app.js`: llamadas `fetch` a `/predict` y `/feedback`
- `src/tapabocas/api/static/styles.css`: estilos mínimos

## Flujo implementado

1. El revisor selecciona una imagen (vista previa local).
2. El frontend envía `POST /predict` con `FormData` (`file`).
3. La UI muestra `label`, `class_id`, `score`, `score_type`, `model_name` y `request_id`.
4. El revisor puede enviar una corrección con `POST /feedback`.
5. La UI muestra confirmación de registro.

## Nota

El frontend muestra el aviso: **"prototipo académico, no usar para decisiones automáticas ni de control de acceso"**.
