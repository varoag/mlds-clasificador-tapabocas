"""Limpieza del inventario con exclusiones y duplicados trazables."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

EXPECTED_LABELS = {0: "WithMask", 1: "WithoutMask"}
REQUIRED_COLUMNS = [
    "row_id", "image_path", "label", "class_name",
    "width_px", "height_px", "mode", "image_sha256",
]
SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass
class CleaningResult:
    """Contenedor de la salida depurada y de los registros retirados."""

    clean_inventory: pd.DataFrame
    quality_excluded_records: pd.DataFrame
    duplicate_records_removed: pd.DataFrame
    summary: dict[str, Any]


def clean_inventory(inventory: pd.DataFrame) -> CleaningResult:
    """Valida el inventario, excluye filas inválidas y deduplica por SHA-256.

    Reglas:
    - Los grupos de hash con etiquetas contradictorias se excluyen por completo.
    - Las filas sin hash válido se excluyen porque no se puede garantizar ausencia de fuga.
    - En duplicados exactos con etiqueta consistente se conserva la primera fila.
    - Cada fila retirada conserva todas sus columnas originales y un motivo explícito.
    """
    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(inventory.columns))
    if missing_columns:
        raise ValueError(f"Faltan columnas obligatorias: {missing_columns}")

    frame = inventory.copy().reset_index(drop=True)
    frame["__source_order"] = range(len(frame))
    numeric_label = pd.to_numeric(frame["label"], errors="coerce")
    width = pd.to_numeric(frame["width_px"], errors="coerce")
    height = pd.to_numeric(frame["height_px"], errors="coerce")
    # Normalizar representación hexadecimal para no dejar pasar hashes equivalentes en mayúsculas.
    frame["image_sha256"] = frame["image_sha256"].astype("string").str.lower()

    # Identificadores de fila repetidos son ambiguos y se excluyen por completo.
    duplicated_row_ids = set(frame.loc[frame["row_id"].duplicated(keep=False), "row_id"])
    # Una misma ruta apuntando a diferentes hashes también es una inconsistencia.
    path_hash_counts = frame.groupby("image_path", dropna=False)["image_sha256"].nunique(dropna=False)
    conflicting_paths = set(path_hash_counts[path_hash_counts > 1].index)

    # Detectar grupos con un mismo contenido binario y etiquetas contradictorias.
    valid_hash_text = frame["image_sha256"].astype("string")
    group_label_counts = (
        frame.assign(__hash=valid_hash_text, __label=numeric_label)
        .dropna(subset=["__hash"])
        .groupby("__hash")["__label"]
        .nunique(dropna=False)
    )
    conflicting_hashes = set(group_label_counts[group_label_counts > 1].index.astype(str))

    quality_reasons: list[list[str]] = [[] for _ in range(len(frame))]
    for position, row in frame.iterrows():
        label_value = numeric_label.iloc[position]
        row_id_value = pd.to_numeric(pd.Series([row["row_id"]]), errors="coerce").iloc[0]
        width_value = width.iloc[position]
        height_value = height.iloc[position]
        hash_value = row["image_sha256"]
        path_value = row["image_path"]
        class_value = str(row["class_name"]) if pd.notna(row["class_name"]) else ""

        if pd.isna(row_id_value):
            quality_reasons[position].append("invalid_row_id")
        elif row_id_value < 0 or not float(row_id_value).is_integer():
            quality_reasons[position].append("invalid_row_id")
        elif row["row_id"] in duplicated_row_ids:
            quality_reasons[position].append("duplicate_row_id")
        if pd.isna(path_value) or not str(path_value).strip():
            quality_reasons[position].append("missing_image_path")
        elif path_value in conflicting_paths:
            quality_reasons[position].append("same_image_path_different_hashes")
        if pd.isna(label_value) or label_value not in EXPECTED_LABELS:
            quality_reasons[position].append("invalid_label")
        elif EXPECTED_LABELS[int(label_value)] != class_value:
            quality_reasons[position].append("label_class_mismatch")
        if pd.isna(width_value) or width_value <= 0 or not float(width_value).is_integer():
            quality_reasons[position].append("invalid_width_px")
        if pd.isna(height_value) or height_value <= 0 or not float(height_value).is_integer():
            quality_reasons[position].append("invalid_height_px")
        if pd.isna(row["mode"]) or not str(row["mode"]).strip():
            quality_reasons[position].append("missing_mode")
        if pd.isna(hash_value) or not SHA256_PATTERN.fullmatch(str(hash_value)):
            quality_reasons[position].append("invalid_image_sha256")
        elif str(hash_value) in conflicting_hashes:
            quality_reasons[position].append("conflicting_labels_for_same_hash")

    reasons_by_row = [";".join(reasons) for reasons in quality_reasons]
    frame["exclusion_reason"] = reasons_by_row
    quality_excluded = frame[frame["exclusion_reason"].ne("")].copy()
    quality_excluded["removal_type"] = "quality_exclusion"

    eligible = frame[frame["exclusion_reason"].eq("")].copy()
    duplicate_mask = eligible.duplicated(subset=["image_sha256"], keep="first")
    duplicate_rows = eligible[duplicate_mask].copy()
    first_rows = eligible[~duplicate_mask].copy()

    kept_lookup = first_rows.set_index("image_sha256")["row_id"].to_dict()
    if not duplicate_rows.empty:
        duplicate_rows["kept_row_id"] = duplicate_rows["image_sha256"].map(kept_lookup)
        duplicate_rows["removal_reason"] = "duplicate_sha256_same_label"
        duplicate_rows["removal_type"] = "duplicate_removal"
    else:
        duplicate_rows["kept_row_id"] = pd.Series(dtype="object")
        duplicate_rows["removal_reason"] = pd.Series(dtype="object")
        duplicate_rows["removal_type"] = pd.Series(dtype="object")

    drop_columns = ["__source_order", "exclusion_reason"]
    clean = first_rows.drop(columns=drop_columns, errors="ignore").reset_index(drop=True)
    clean["label"] = pd.to_numeric(clean["label"], errors="raise").astype("int64")
    clean["width_px"] = pd.to_numeric(clean["width_px"], errors="raise").astype("int64")
    clean["height_px"] = pd.to_numeric(clean["height_px"], errors="raise").astype("int64")
    quality_excluded = quality_excluded.drop(columns=["__source_order"], errors="ignore")
    duplicate_rows = duplicate_rows.drop(columns=["__source_order", "exclusion_reason"], errors="ignore")

    summary = {
        "input_records": int(len(frame)),
        "quality_excluded_records": int(len(quality_excluded)),
        "duplicate_records_removed": int(len(duplicate_rows)),
        "clean_records": int(len(clean)),
        "unique_sha256_after_cleaning": int(clean["image_sha256"].nunique()),
        "conflicting_hash_groups": int(len(conflicting_hashes)),
        "class_distribution_after_cleaning": {
            str(key): int(value) for key, value in clean["class_name"].value_counts().items()
        },
    }
    return CleaningResult(clean, quality_excluded, duplicate_rows, summary)


def combine_removed_records(
    quality_excluded: pd.DataFrame, duplicate_records_removed: pd.DataFrame
) -> pd.DataFrame:
    """Combina exclusiones por calidad y duplicados sin perder la razón de retiro."""
    quality = quality_excluded.copy()
    duplicates = duplicate_records_removed.copy()
    if not quality.empty:
        quality["removal_reason"] = quality["exclusion_reason"]
    frames = [part for part in (quality, duplicates) if not part.empty]
    if not frames:
        return pd.DataFrame(columns=REQUIRED_COLUMNS + [
            "exclusion_reason", "removal_reason", "removal_type", "kept_row_id"
        ])
    return pd.concat(frames, ignore_index=True, sort=False)
