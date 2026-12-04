# Flujo técnico de EDA y preprocesamiento

Este documento complementa la arquitectura general que ya existe en `docs/architecture.md`; no pretende reemplazarla.

## Flujo EDA

```text
train.parquet + inventory.csv
             |
             v
   validación de estructura
             |
             v
      perfil del dataset
             |
   +---------+----------+
   |         |          |
 clases  dimensiones  calidad
   |         |          |
   +---------+----------+
             |
             v
   reports/figures + reports/tables
             |
             v
       docs/data/data_summary.md
```

## Flujo de preprocesamiento

```text
inventory.csv (solo lectura)
             |
             v
     validación de registros
             |
      +------+------+
      |             |
 calidad inválida  duplicados SHA-256
      |             |
 exclusión trazable conservar primera
      +------+------+
             |
             v
     clean_inventory.csv
             |
             v
 división estratificada por hash
             |
      +------+------+------+
      |             |      |
    train         validation test
```

## Decisiones

- Los módulos de `src/` implementan lógica reutilizable y no escriben archivos por defecto.
- Los scripts controlan rutas, orquestación y persistencia.
- Los archivos originales no se modifican.
- Los grupos SHA-256 permanecen completos en una única partición.
- La transformación de píxeles es configurable y la exportación física es opcional.
- Esta fase no entrena modelos.
