"""Análisis de características visuales y generación de figuras del EDA."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from PIL import Image

from tapabocas.eda.dataset_analysis import CLASS_ORDER

sns.set_theme(style="whitegrid", context="notebook")


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def plot_class_distribution(distribution: pd.DataFrame, output_path: Path) -> Path:
    """Guarda un gráfico de barras con el conteo de cada clase."""
    _ensure_parent(output_path)
    fig, ax = plt.subplots(figsize=(8, 5))
    values = distribution.reindex(CLASS_ORDER)
    bars = ax.bar(values.index.astype(str), values["count"].to_numpy())
    ax.set(title="Distribución de fotografías por clase", xlabel="Clase", ylabel="Cantidad")
    ax.bar_label(bars, fmt="%.0f")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_image_dimensions(inventory: pd.DataFrame, output_path: Path) -> Path:
    """Guarda histogramas de ancho y alto por clase, sin KDE para evitar singularidades."""
    _ensure_parent(output_path)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for axis, column, label in zip(axes, ["width_px", "height_px"], ["Ancho", "Alto"]):
        sns.histplot(
            data=inventory, x=column, hue="class_name", bins=40,
            kde=False, element="step", stat="count", ax=axis,
        )
        axis.set(title=f"Distribución del {label.lower()}", xlabel=f"{label} (píxeles)", ylabel="Imágenes")
    fig.suptitle("Distribución de dimensiones por clase", fontsize=14)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_aspect_ratio(inventory: pd.DataFrame, output_path: Path) -> Path:
    """Guarda distribución de la proporción de aspecto; admite variables constantes."""
    _ensure_parent(output_path)
    frame = inventory.copy()
    frame["aspect_ratio"] = pd.to_numeric(frame["width_px"], errors="coerce") / pd.to_numeric(
        frame["height_px"], errors="coerce"
    ).where(pd.to_numeric(frame["height_px"], errors="coerce") > 0)
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.histplot(data=frame, x="aspect_ratio", hue="class_name", bins=20, kde=False, ax=ax)
    ax.set(title="Distribución de proporciones de aspecto", xlabel="Ancho / alto", ylabel="Cantidad")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_color_modes(inventory: pd.DataFrame, output_path: Path) -> Path:
    """Guarda el número de imágenes por modo de color y clase."""
    _ensure_parent(output_path)
    counts = pd.crosstab(inventory["class_name"], inventory["mode"])
    fig, ax = plt.subplots(figsize=(8, 5))
    if counts.empty or counts.to_numpy().sum() == 0:
        ax.text(0.5, 0.5, "No hay modos de color disponibles", ha="center", va="center")
        ax.set_axis_off()
    else:
        counts.plot(kind="bar", ax=ax)
        ax.set(title="Modos de color por clase", xlabel="Clase", ylabel="Cantidad de imágenes")
        ax.legend(title="Modo")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_duplicate_hashes(inventory: pd.DataFrame, output_path: Path) -> Path:
    """Grafica la frecuencia de grupos de hashes repetidos."""
    _ensure_parent(output_path)
    frequencies = inventory["image_sha256"].dropna().astype(str).value_counts()
    repeated_frequency = frequencies[frequencies > 1].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(8, 5))
    if repeated_frequency.empty:
        ax.text(0.5, 0.5, "No se identificaron hashes repetidos", ha="center", va="center")
        ax.set_axis_off()
    else:
        bars = ax.bar(repeated_frequency.index.astype(str), repeated_frequency.values)
        ax.set(title="Frecuencia de grupos de imágenes duplicadas", xlabel="Apariciones del mismo hash", ylabel="Grupos de hashes")
        ax.bar_label(bars)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_missing_values(missing_report: pd.DataFrame, output_path: Path) -> Path:
    """Guarda el conteo de faltantes; hace explícita la ausencia de faltantes."""
    _ensure_parent(output_path)
    fig, ax = plt.subplots(figsize=(10, 5))
    values = missing_report["missing_count"]
    bars = ax.bar(values.index.astype(str), values.values)
    ax.bar_label(bars)
    ax.set(title="Valores faltantes por variable", xlabel="Variable", ylabel="Valores faltantes")
    ax.tick_params(axis="x", rotation=35)
    if int(values.sum()) == 0:
        ax.text(0.5, 0.9, "No se detectaron valores faltantes", transform=ax.transAxes, ha="center")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_resolution_distribution(resolution_counts: pd.DataFrame, output_path: Path) -> Path:
    """Guarda barras agrupadas con conteos por intervalo de resolución."""
    _ensure_parent(output_path)
    fig, ax = plt.subplots(figsize=(11, 5))
    resolution_counts.plot(kind="bar", ax=ax)
    ax.set(title="Comparación de resoluciones entre categorías", xlabel="Rango de ancho (píxeles)", ylabel="Cantidad de imágenes")
    ax.tick_params(axis="x", rotation=25)
    ax.legend(title="Clase")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_image_samples(
    inventory: pd.DataFrame,
    parquet_frame: pd.DataFrame,
    output_path: Path,
    samples_per_class: int = 5,
    random_state: int = 42,
) -> Path:
    """Guarda muestras reales por clase mediante la ruta embebida en el Parquet."""
    _ensure_parent(output_path)

    def basename(value: Any) -> str:
        return str(value).replace("\\", "/").split("/")[-1]

    image_by_path: dict[str, bytes] = {}
    for item in parquet_frame["image"]:
        path_value = item.get("path")
        image_bytes = item.get("bytes")
        if path_value and image_bytes:
            image_by_path[basename(path_value)] = image_bytes

    fig, axes = plt.subplots(2, samples_per_class, figsize=(3.0 * samples_per_class, 6))
    if samples_per_class == 1:
        axes = axes.reshape(2, 1)
    for row_index, class_name in enumerate(CLASS_ORDER):
        candidates = inventory[inventory["class_name"] == class_name]
        selected = candidates.sample(
            n=min(samples_per_class, len(candidates)), random_state=random_state
        )
        for column_index in range(samples_per_class):
            axis = axes[row_index, column_index]
            axis.axis("off")
            if column_index >= len(selected):
                continue
            record = selected.iloc[column_index]
            image_bytes = image_by_path.get(basename(record["image_path"]))
            if not image_bytes:
                axis.set_title(f"{class_name}\nImagen no localizada", fontsize=8)
                continue
            with Image.open(io.BytesIO(image_bytes)) as image:
                axis.imshow(image.convert("RGB"))
                axis.set_title(f"{class_name}\n{image.width} × {image.height}", fontsize=9)
    fig.suptitle("Muestras reales de imágenes por clase", fontsize=14)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output_path
