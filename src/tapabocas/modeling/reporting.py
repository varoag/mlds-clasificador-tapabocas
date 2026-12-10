"""Exportación de tablas y reportes Markdown con métricas ejecutadas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _fmt(value: Any) -> str:
    if isinstance(value, (float, np.floating)):
        return f"{float(value):.4f}"
    return str(value)


def _markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No disponible._\n"
    header = "| " + " | ".join(columns) + " |"
    separator = "|" + "|".join("---" for _ in columns) + "|"
    body = ["| " + " | ".join(_fmt(row.get(column, "")) for column in columns) + " |" for row in rows]
    return "\n".join([header, separator, *body]) + "\n"


def write_reports(
    output_dir: Path,
    docs_dir: Path,
    comparison_rows: list[dict[str, Any]],
    metric_payload: dict[str, Any],
    selected_model: str,
    selected_features: list[str],
    resolution_rows: list[dict[str, Any]],
    image_size: int,
    top_k: int,
    seed: int,
) -> None:
    """Guarda métricas, tabla comparativa, gráfico y dos informes técnicos."""
    output_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)
    comparison = pd.DataFrame(comparison_rows)
    comparison.to_csv(output_dir / "model_comparison.csv", index=False)
    (output_dir / "metrics.json").write_text(
        json.dumps(metric_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pd.DataFrame({"feature": selected_features}).to_csv(
        output_dir / "selected_features.csv", index=False
    )

    plot_data = comparison[comparison["split"].isin(["validation", "test"])].copy()
    if not plot_data.empty:
        pivot = plot_data.pivot(index="model", columns="split", values="f1_macro")
        ax = pivot.plot(kind="bar", figsize=(9, 5), rot=15)
        ax.set_title("Comparación de modelos — F1 macro")
        ax.set_ylabel("F1 macro")
        ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=0.25)
        plt.tight_layout()
        plt.savefig(output_dir / "model_comparison.png", dpi=160)
        plt.close()

    validation_rows = [row for row in comparison_rows if row["split"] == "validation"]
    test_rows = [row for row in comparison_rows if row["split"] == "test"]
    metric_cols = ["model", "accuracy", "balanced_accuracy", "precision_macro", "recall_macro", "f1_macro"]
    baseline_report = [
        "# Reporte de línea base y comparación de modelos",
        "",
        "## Diseño de comparación",
        "",
        "La línea base es `DummyClassifier(strategy=prior)`. Los clasificadores visuales son SVC RBF y Random Forest. La selección del candidato se realiza con F1 macro en validation; test se reserva para la evaluación final.",
        "",
        "## Resultados en validación",
        "",
        _markdown_table(validation_rows, metric_cols),
        "## Resultados en prueba",
        "",
        _markdown_table(test_rows, metric_cols),
        "## Interpretación",
        "",
        f"El candidato seleccionado por validation fue **{selected_model}**. La prueba final se reporta para comparación y no se utiliza para cambiar esta selección.",
        "La línea base es un punto de referencia, no un modelo de uso. Un modelo visual debería superarla de forma consistente, especialmente en balanced accuracy y F1 macro.",
        "",
        "## Reproducibilidad",
        "",
        f"Configuración: `image_size={image_size}`, `top_k={top_k}`, `seed={seed}`. Ver `reports/modeling/metrics.json` para métricas completas y matrices de confusión.",
        "",
    ]
    (docs_dir / "reporte_linea_base.md").write_text("\n".join(baseline_report), encoding="utf-8")

    selected_test = metric_payload["test"][selected_model]
    final_report = [
        "# Reporte del modelo final",
        "",
        f"## Modelo seleccionado: {selected_model}",
        "",
        "La selección se hizo exclusivamente con F1 macro de validation. El modelo final se volvió a ajustar con train + validation y se evaluó una sola vez en test.",
        "",
        "## Métricas finales en test",
        "",
        _markdown_table(
            [{"Métrica": key, "Valor": value} for key, value in selected_test.items() if key in ["n", "accuracy", "balanced_accuracy", "precision_macro", "recall_macro", "f1_macro", "f1_weighted"]],
            ["Métrica", "Valor"],
        ),
        "## Matriz de confusión",
        "",
        "Filas: etiqueta real; columnas: predicción. Orden de etiquetas: `0=WithMask`, `1=WithoutMask`.",
        "",
        "```text",
        str(selected_test["confusion_matrix_labels_0_1"]),
        "```",
        "## Características seleccionadas",
        "",
        f"Se conservaron {len(selected_features)} características. Primeras 30: " + ", ".join(selected_features[:30]),
        "",
        "## Desempeño por resolución original",
        "",
        "Este análisis es diagnóstico y no incorpora la resolución original como predictor.",
        "",
        _markdown_table(
            resolution_rows,
            ["resolution_group", "n", "accuracy", "balanced_accuracy", "f1_macro"],
        ),
        "## Limitaciones e interpretación",
        "",
        "El EDA previo identificó una diferencia fuerte de resolución por clase. Por tanto, el rendimiento global debe leerse junto con la tabla por rangos. Si faltan subgrupos o tienen pocas observaciones, sus métricas son inestables. La separación por hash evita duplicados exactos entre particiones, pero no garantiza independencia por identidad de persona, cámara o fuente.",
        "El resultado no demuestra detección de rostros en fotografías completas ni generalización fuera del conjunto de origen.",
        "",
        "## Configuración reproducible",
        "",
        f"`image_size={image_size}`, `top_k={top_k}`, `seed={seed}`. Predicciones, métricas completas y características seleccionadas se guardan en `reports/modeling/`.",
        "",
    ]
    (docs_dir / "reporte_modelo_final.md").write_text("\n".join(final_report), encoding="utf-8")
