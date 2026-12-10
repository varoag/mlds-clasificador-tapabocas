"""Métricas y diagnósticos de clasificación."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


def calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    """Calcula métricas agregadas y por clase para etiquetas 0=WithMask, 1=WithoutMask."""
    return {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "precision_macro": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1_weighted": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "confusion_matrix_labels_0_1": confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist(),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=[0, 1],
            target_names=["WithMask", "WithoutMask"],
            output_dict=True,
            zero_division=0,
        ),
    }


def resolution_group_metrics(
    metadata: pd.DataFrame, y_true: np.ndarray, y_pred: np.ndarray
) -> list[dict[str, Any]]:
    """Desglosa test por rangos de ancho original si está disponible."""
    if "width_px" not in metadata.columns:
        return []
    widths = pd.to_numeric(metadata["width_px"], errors="coerce")
    categories = pd.cut(
        widths,
        bins=[-np.inf, 64, 128, 192, 224, 320, np.inf],
        labels=["<64", "64-127", "128-191", "192-223", "224-319", ">=320"],
        right=False,
    )
    result: list[dict[str, Any]] = []
    for category in categories.cat.categories:
        mask = (categories == category).to_numpy()
        if not mask.any():
            continue
        metrics = calculate_metrics(y_true[mask], y_pred[mask])
        result.append({"resolution_group": str(category), **metrics})
    invalid = widths.isna().to_numpy()
    if invalid.any():
        metrics = calculate_metrics(y_true[invalid], y_pred[invalid])
        result.append({"resolution_group": "unknown", **metrics})
    return result
