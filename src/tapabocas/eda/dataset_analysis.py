"""Estadísticas descriptivas y distribución de clases del inventario."""

from __future__ import annotations

from typing import Any

import pandas as pd

CLASS_MAPPING = {0: "WithMask", 1: "WithoutMask"}
CLASS_ORDER = ["WithMask", "WithoutMask"]


def dataset_overview(inventory: pd.DataFrame) -> dict[str, Any]:
    """Retorna dimensiones, columnas, clases y tipos del inventario."""
    return {
        "records": int(len(inventory)),
        "columns_count": int(len(inventory.columns)),
        "columns": [str(column) for column in inventory.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in inventory.dtypes.items()},
        "class_counts": {
            str(key): int(value)
            for key, value in inventory.get("class_name", pd.Series(dtype=str))
            .value_counts(dropna=False)
            .items()
        },
    }


def class_distribution(inventory: pd.DataFrame) -> pd.DataFrame:
    """Calcula cantidades y porcentajes por clase, incluyendo clases ausentes."""
    if "class_name" not in inventory.columns:
        raise ValueError("El inventario debe contener la columna 'class_name'.")
    counts = inventory["class_name"].value_counts().reindex(CLASS_ORDER, fill_value=0)
    total = int(counts.sum())
    percentages = counts.div(total).mul(100) if total else counts.astype(float)
    return pd.DataFrame(
        {"count": counts.astype(int), "percentage": percentages.astype(float).round(4)}
    ).rename_axis("class_name")


def descriptive_statistics(inventory: pd.DataFrame) -> pd.DataFrame:
    """Calcula estadísticas globales y por clase para ancho, alto y aspecto."""
    required = {"width_px", "height_px", "class_name"}
    missing = required - set(inventory.columns)
    if missing:
        raise ValueError(f"Faltan columnas para estadísticas de imagen: {sorted(missing)}")

    frame = inventory.copy()
    frame["width_px"] = pd.to_numeric(frame["width_px"], errors="coerce")
    frame["height_px"] = pd.to_numeric(frame["height_px"], errors="coerce")
    frame["aspect_ratio"] = frame["width_px"].div(
        frame["height_px"].where(frame["height_px"] > 0)
    )
    variables = ["width_px", "height_px", "aspect_ratio"]
    records: list[dict[str, Any]] = []

    scopes = [("all", frame)] + [
        (str(class_name), subset)
        for class_name, subset in frame.groupby("class_name", dropna=False)
    ]
    for scope, subset in scopes:
        for variable in variables:
            values = subset[variable].dropna()
            records.append({
                "scope": scope,
                "variable": variable,
                "count": int(values.count()),
                "mean": float(values.mean()) if len(values) else None,
                "median": float(values.median()) if len(values) else None,
                "std": float(values.std()) if len(values) > 1 else 0.0 if len(values) == 1 else None,
                "min": float(values.min()) if len(values) else None,
                "max": float(values.max()) if len(values) else None,
            })
    return pd.DataFrame.from_records(records)


def resolution_distribution(
    inventory: pd.DataFrame,
    bins: list[float] | None = None,
    labels: list[str] | None = None,
) -> pd.DataFrame:
    """Calcula frecuencias y porcentajes por rango de ancho y clase."""
    bins = bins or [0, 64, 128, 192, 224, 320, float("inf")]
    labels = labels or [
        "Menos de 64", "64 a 127", "128 a 191", "192 a 223", "224 a 319", "320 o más"
    ]
    if "width_px" not in inventory or "class_name" not in inventory:
        raise ValueError("Se requieren las columnas width_px y class_name.")
    frame = inventory[["width_px", "class_name"]].copy()
    frame["width_px"] = pd.to_numeric(frame["width_px"], errors="coerce")
    frame["resolution_range"] = pd.cut(
        frame["width_px"], bins=bins, labels=labels, right=False, include_lowest=True
    )
    counts = pd.crosstab(frame["resolution_range"], frame["class_name"])
    return counts.reindex(index=labels, fill_value=0).reindex(columns=CLASS_ORDER, fill_value=0)


def class_imbalance(inventory: pd.DataFrame) -> dict[str, Any]:
    """Cuantifica el balance global de clases mediante proporciones y razón mayor/menor."""
    distribution = class_distribution(inventory)["count"]
    total = int(distribution.sum())
    positive_counts = distribution[distribution > 0]
    ratio = (
        float(positive_counts.max() / positive_counts.min()) if len(positive_counts) > 1 else None
    )
    return {
        "total": total,
        "class_counts": distribution.to_dict(),
        "class_percentages": class_distribution(inventory)["percentage"].to_dict(),
        "majority_to_minority_ratio": ratio,
        "is_balanced_by_ratio_1_5": bool(ratio is not None and ratio <= 1.5),
    }
