"""Carga de particiones e imágenes reales del Parquet con controles anti-fuga."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REQUIRED_SPLIT_COLUMNS = {"image_sha256", "label"}
SPLIT_NAMES = ("train", "validation", "test")


def _sha256(binary: bytes) -> str:
    return hashlib.sha256(binary).hexdigest()


def _as_image_record(value: Any) -> dict[str, Any]:
    if hasattr(value, "as_py"):
        value = value.as_py()
    if isinstance(value, dict):
        return value
    raise ValueError(
        "La columna 'image' del Parquet no contiene estructuras con claves 'bytes' y 'path'."
    )


def load_parquet_images(parquet_path: Path) -> tuple[dict[str, bytes], dict[str, int]]:
    """Devuelve mapas hash->bytes y hash->label desde el Parquet fuente."""
    parquet_path = Path(parquet_path)
    if not parquet_path.exists():
        raise FileNotFoundError(f"No existe el Parquet fuente: {parquet_path}")
    try:
        frame = pd.read_parquet(parquet_path, columns=["image", "label"])
    except Exception as exc:
        prefix = parquet_path.read_bytes()[:100] if parquet_path.stat().st_size < 1024 else b""
        if b"git-lfs.github.com/spec" in prefix:
            raise RuntimeError(
                f"{parquet_path} contiene un puntero Git LFS, no el Parquet real. "
                "Ejecuta `git lfs pull` y repite."
            ) from exc
        raise RuntimeError(f"No se pudo leer {parquet_path} como Parquet: {exc}") from exc
    if not {"image", "label"}.issubset(frame.columns):
        raise ValueError("El Parquet debe incluir las columnas 'image' y 'label'.")

    bytes_by_hash: dict[str, bytes] = {}
    labels_by_hash: dict[str, int] = {}
    for record_value, label_value in zip(frame["image"], frame["label"], strict=True):
        record = _as_image_record(record_value)
        binary = record.get("bytes")
        if not isinstance(binary, (bytes, bytearray, memoryview)):
            raise ValueError("Se encontró una imagen sin bytes binarios válidos en el Parquet.")
        digest = _sha256(bytes(binary))
        label = int(label_value)
        if label not in (0, 1):
            raise ValueError(f"Etiqueta no soportada en Parquet: {label}")
        if digest in labels_by_hash and labels_by_hash[digest] != label:
            raise ValueError(f"El mismo contenido binario tiene etiquetas contradictorias: {digest}")
        bytes_by_hash[digest] = bytes(binary)
        labels_by_hash[digest] = label
    if not bytes_by_hash:
        raise ValueError("El Parquet no contiene imágenes válidas.")
    return bytes_by_hash, labels_by_hash


def load_split_manifests(processed_dir: Path) -> dict[str, pd.DataFrame]:
    """Lee los tres CSV y comprueba que las particiones no compartan hashes."""
    processed_dir = Path(processed_dir)
    frames: dict[str, pd.DataFrame] = {}
    hash_sets: dict[str, set[str]] = {}
    for split in SPLIT_NAMES:
        path = processed_dir / f"{split}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Falta el archivo de partición: {path}")
        frame = pd.read_csv(path)
        missing = REQUIRED_SPLIT_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"{path} no contiene las columnas requeridas: {sorted(missing)}")
        if frame.empty:
            raise ValueError(f"La partición {split} está vacía.")
        frame["image_sha256"] = frame["image_sha256"].astype(str).str.lower()
        frame["label"] = pd.to_numeric(frame["label"], errors="raise").astype(int)
        if not frame["label"].isin([0, 1]).all():
            raise ValueError(f"La partición {split} contiene etiquetas distintas de 0 y 1.")
        if frame["image_sha256"].duplicated().any():
            raise ValueError(f"La partición {split} contiene hashes repetidos.")
        frames[split] = frame
        hash_sets[split] = set(frame["image_sha256"])
    for left_index, left in enumerate(SPLIT_NAMES):
        for right in SPLIT_NAMES[left_index + 1 :]:
            overlap = hash_sets[left] & hash_sets[right]
            if overlap:
                raise ValueError(
                    f"Fuga de datos: {len(overlap)} hashes aparecen en {left} y {right}."
                )
    if frames["train"]["label"].nunique() < 2:
        raise ValueError("Entrenamiento necesita ambas clases.")
    return frames


def materialize_split(
    manifest: pd.DataFrame,
    bytes_by_hash: dict[str, bytes],
    labels_by_hash: dict[str, int],
    split_name: str,
) -> tuple[list[bytes], np.ndarray, pd.DataFrame]:
    """Resuelve las imágenes por hash y devuelve bytes, etiquetas y metadatos."""
    images: list[bytes] = []
    labels: list[int] = []
    missing: list[str] = []
    for row in manifest.itertuples(index=False):
        digest = str(getattr(row, "image_sha256")).lower()
        if digest not in bytes_by_hash:
            missing.append(digest)
            continue
        label = int(getattr(row, "label"))
        if labels_by_hash[digest] != label:
            raise ValueError(
                f"Etiqueta distinta entre Parquet e inventario para {digest} ({split_name})."
            )
        images.append(bytes_by_hash[digest])
        labels.append(label)
    if missing:
        raise ValueError(
            f"No se encontraron {len(missing)} imágenes de {split_name} en el Parquet. "
            f"Primeros hashes: {missing[:3]}"
        )
    return images, np.asarray(labels, dtype=np.int64), manifest.reset_index(drop=True).copy()
