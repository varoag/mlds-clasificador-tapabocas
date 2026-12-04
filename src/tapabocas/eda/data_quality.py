"""Auditorías de calidad del inventario y de las imágenes fuente."""

from __future__ import annotations

import hashlib
import io
import re
from collections import Counter
from typing import Any, Iterable

import pandas as pd
from PIL import Image

REQUIRED_INVENTORY_COLUMNS = [
    "row_id", "image_path", "label", "class_name",
    "width_px", "height_px", "mode", "image_sha256",
]
EXPECTED_LABELS = {0: "WithMask", 1: "WithoutMask"}
SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


def missing_values_report(inventory: pd.DataFrame) -> pd.DataFrame:
    """Cuenta nulos y cadenas vacías por variable."""
    missing = inventory.isna().sum().astype(int)
    blank = pd.Series(0, index=inventory.columns, dtype="int64")
    for column in inventory.select_dtypes(include=["object", "string"]).columns:
        blank[column] = inventory[column].astype("string").str.strip().eq("").fillna(False).sum()
    counts = missing.add(blank, fill_value=0).astype(int)
    return pd.DataFrame(
        {
            "missing_count": counts,
            "missing_percentage": (counts / max(len(inventory), 1) * 100).round(4),
        }
    )


def duplicate_hash_report(inventory: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Retorna grupos de SHA repetidos y métricas reconciliables de duplicidad."""
    if "image_sha256" not in inventory:
        raise ValueError("El inventario debe contener image_sha256.")
    valid_hashes = inventory["image_sha256"].dropna().astype(str).str.lower()
    valid_hashes = valid_hashes[valid_hashes.str.fullmatch(SHA256_PATTERN)]
    frequency = valid_hashes.value_counts()
    repeated = frequency[frequency > 1]
    groups = (
        inventory[inventory["image_sha256"].astype("string").str.lower().isin(repeated.index)]
        .groupby("image_sha256", dropna=False)
        .agg(
            occurrences=("image_sha256", "size"),
            number_of_labels=("label", "nunique"),
            classes=("class_name", lambda values: "|".join(sorted(set(values.astype(str))))),
            image_paths=("image_path", lambda values: "|".join(values.astype(str))),
        )
        .reset_index()
    )
    metrics = {
        "total_records": int(len(inventory)),
        "unique_non_null_hashes": int(valid_hashes.nunique()),
        "repeated_hash_groups": int(len(repeated)),
        "records_in_duplicate_groups": int(repeated.sum()),
        "additional_duplicate_records": int((repeated - 1).sum()),
        "hash_groups_with_label_conflicts": int((groups["number_of_labels"] > 1).sum()),
    }
    return groups, metrics


def validate_inventory(inventory: pd.DataFrame) -> dict[str, Any]:
    """Genera verificaciones de esquema, etiquetas, dimensiones y hashes."""
    missing_columns = sorted(set(REQUIRED_INVENTORY_COLUMNS) - set(inventory.columns))
    if missing_columns:
        raise ValueError(f"Faltan columnas obligatorias: {missing_columns}")

    frame = inventory.copy()
    numeric_labels = pd.to_numeric(frame["label"], errors="coerce")
    widths = pd.to_numeric(frame["width_px"], errors="coerce")
    heights = pd.to_numeric(frame["height_px"], errors="coerce")

    valid_label_mask = numeric_labels.isin(EXPECTED_LABELS)
    expected_names = numeric_labels.map(EXPECTED_LABELS)
    label_class_match = expected_names.eq(frame["class_name"].astype(str))
    positive_dimensions = widths.gt(0) & heights.gt(0)
    valid_hashes = frame["image_sha256"].astype("string").str.fullmatch(SHA256_PATTERN).fillna(False)
    nonblank_paths = frame["image_path"].astype("string").str.strip().ne("").fillna(False)

    duplicate_groups, duplicate_metrics = duplicate_hash_report(frame)
    return {
        "records": int(len(frame)),
        "missing_values": missing_values_report(frame).to_dict(orient="index"),
        "invalid_labels": int((~valid_label_mask).sum()),
        "label_class_mismatches": int((valid_label_mask & ~label_class_match).sum()),
        "invalid_dimensions": int((~positive_dimensions).sum()),
        "invalid_sha256": int((~valid_hashes).sum()),
        "blank_image_paths": int((~nonblank_paths).sum()),
        "duplicate_row_ids": int(frame["row_id"].duplicated(keep=False).sum()),
        "duplicate_image_paths": int(frame["image_path"].duplicated(keep=False).sum()),
        "duplicate_hashes": duplicate_metrics,
        "duplicate_hash_groups": duplicate_groups,
    }


def validate_image_records(image_records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Verifica bytes de imágenes, devolviendo errores y contadores reales."""
    valid_count = 0
    invalid_records: list[dict[str, Any]] = []
    formats: Counter[str] = Counter()
    modes: Counter[str] = Counter()
    dimensions: list[tuple[int, int]] = []

    for index, record in enumerate(image_records):
        try:
            image_bytes = record.get("bytes")
            if not image_bytes:
                raise ValueError("Contenido binario vacío.")
            with Image.open(io.BytesIO(image_bytes)) as image:
                image.verify()
            with Image.open(io.BytesIO(image_bytes)) as image:
                valid_count += 1
                formats[str(image.format)] += 1
                modes[str(image.mode)] += 1
                dimensions.append((int(image.width), int(image.height)))
        except Exception as error:  # Captura registros individuales sin detener toda la auditoría.
            invalid_records.append({"parquet_index": index, "error": str(error)})

    return {
        "total": valid_count + len(invalid_records),
        "valid": valid_count,
        "invalid": len(invalid_records),
        "formats": dict(formats),
        "modes": dict(modes),
        "invalid_records": pd.DataFrame(invalid_records),
        "dimensions": dimensions,
    }


def validate_parquet_inventory_alignment(
    inventory: pd.DataFrame, parquet_frame: pd.DataFrame
) -> dict[str, Any]:
    """Compara rutas, etiquetas y dimensiones por nombre de archivo.

    La comparación por basename evita asumir que el orden del Parquet coincide
    siempre con el del inventario. Las dimensiones se consultan desde los bytes.
    """
    if "image" not in parquet_frame or "label" not in parquet_frame or "image_path" not in inventory:
        raise ValueError("Se requieren image/label en Parquet e image_path en inventario.")

    def basename(value: Any) -> str | None:
        if value is None or pd.isna(value):
            return None
        return str(value).replace("\\", "/").split("/")[-1]

    def normalized_label(value: Any) -> str:
        try:
            return str(int(float(value)))
        except (TypeError, ValueError):
            return str(value)

    parquet_paths: list[str | None] = []
    parquet_pairs: list[tuple[str, str]] = []
    actual_dimensions: dict[str, tuple[int, int]] = {}
    actual_hashes: dict[str, str] = {}
    decode_errors = 0
    for image_record, label in zip(parquet_frame["image"], parquet_frame["label"]):
        path = basename(image_record.get("path"))
        parquet_paths.append(path)
        if path is not None and pd.notna(label):
            parquet_pairs.append((path, normalized_label(label)))
        image_bytes = image_record.get("bytes")
        if path is not None and image_bytes:
            actual_hashes[path] = hashlib.sha256(image_bytes).hexdigest()
            try:
                with Image.open(io.BytesIO(image_bytes)) as image:
                    actual_dimensions[path] = (int(image.width), int(image.height))
            except Exception:
                decode_errors += 1

    inventory_paths = inventory["image_path"].map(basename).tolist()
    inventory_pairs = [
        (path, normalized_label(label))
        for path, label in zip(inventory_paths, inventory["label"])
        if path is not None and pd.notna(label)
    ]
    parquet_counts = Counter(path for path in parquet_paths if path is not None)
    inventory_counts = Counter(path for path in inventory_paths if path is not None)
    path_label_match = Counter(parquet_pairs) == Counter(inventory_pairs)

    inventory_dimensions = {}
    inventory_hashes = {}
    for path, width, height, image_hash in zip(
        inventory_paths, inventory["width_px"], inventory["height_px"], inventory["image_sha256"]
    ):
        if path is not None:
            inventory_dimensions[path] = (int(width), int(height))
            if pd.notna(image_hash):
                inventory_hashes[path] = str(image_hash).lower()
    dimension_mismatches = []
    for path in set(actual_dimensions) & set(inventory_dimensions):
        if actual_dimensions[path] != inventory_dimensions[path]:
            dimension_mismatches.append({
                "image_path": path,
                "parquet_dimensions": actual_dimensions[path],
                "inventory_dimensions": inventory_dimensions[path],
            })

    hash_mismatches = [
        {"image_path": path, "parquet_sha256": actual_hashes[path], "inventory_sha256": inventory_hashes[path]}
        for path in set(actual_hashes) & set(inventory_hashes)
        if actual_hashes[path] != inventory_hashes[path]
    ]

    return {
        "parquet_records": len(parquet_paths),
        "inventory_records": len(inventory_paths),
        "matching_path_multiset": parquet_counts == inventory_counts,
        "matching_path_and_label_multiset": path_label_match,
        "matching_unique_basenames": len(set(parquet_counts) & set(inventory_counts)),
        "parquet_unique_basenames": len(parquet_counts),
        "inventory_unique_basenames": len(inventory_counts),
        "paths_only_in_parquet": sorted(set(parquet_counts) - set(inventory_counts)),
        "paths_only_in_inventory": sorted(set(inventory_counts) - set(parquet_counts)),
        "dimension_mismatch_count": len(dimension_mismatches),
        "dimension_mismatches_sample": dimension_mismatches[:20],
        "image_sha256_mismatch_count": len(hash_mismatches),
        "image_sha256_mismatches_sample": hash_mismatches[:20],
        "image_decode_errors_during_alignment": decode_errors,
    }
