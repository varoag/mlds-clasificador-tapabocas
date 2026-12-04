"""Transformaciones reproducibles de imágenes; no crea tensores de modelos."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps


def load_image(source: bytes | bytearray | Path | str | Image.Image | dict[str, Any]) -> Image.Image:
    """Carga una imagen desde bytes, ruta, PIL o la estructura anidada del Parquet."""
    if isinstance(source, Image.Image):
        return source.copy()
    if isinstance(source, dict):
        source = source.get("bytes")
    if isinstance(source, (bytes, bytearray)):
        return Image.open(io.BytesIO(source)).copy()
    if isinstance(source, (str, Path)):
        return Image.open(source).copy()
    raise TypeError("source debe ser bytes, ruta, PIL.Image o dict con clave 'bytes'.")


def preprocess_image(
    source: bytes | bytearray | Path | str | Image.Image | dict[str, Any],
    image_size: int | tuple[int, int] = 128,
    normalize: bool = True,
    preserve_aspect_ratio: bool = True,
) -> np.ndarray:
    """Convierte a RGB, redimensiona y devuelve HWC uint8 o float32 en [0, 1].

    Cuando preserve_aspect_ratio=True se usa padding centrado (sin recortar contenido).
    El tamaño se expresa como (ancho, alto), siguiendo la convención de Pillow.
    """
    if isinstance(image_size, int):
        target_size = (image_size, image_size)
    else:
        target_size = tuple(image_size)
    if len(target_size) != 2 or any(int(value) <= 0 for value in target_size):
        raise ValueError("image_size debe ser entero positivo o (ancho, alto) positivo.")
    target_size = (int(target_size[0]), int(target_size[1]))

    image = load_image(source).convert("RGB")
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    if preserve_aspect_ratio:
        image = ImageOps.pad(image, target_size, method=resampling, color=(0, 0, 0), centering=(0.5, 0.5))
    else:
        image = image.resize(target_size, resampling)

    array = np.asarray(image, dtype=np.uint8)
    expected_shape = (target_size[1], target_size[0], 3)
    if array.shape != expected_shape:
        raise ValueError(f"Forma transformada inesperada: {array.shape}; esperada: {expected_shape}")
    if normalize:
        normalized = array.astype(np.float32) / np.float32(255.0)
        if not np.isfinite(normalized).all() or normalized.min() < 0 or normalized.max() > 1:
            raise ValueError("La normalización produjo valores fuera del intervalo [0, 1].")
        return normalized
    return array


def export_processed_images(
    inventory,
    parquet_frame,
    output_dir: Path,
    image_size: int = 128,
) -> int:
    """Exporta PNG RGB redimensionados, relacionados por basename image_path/path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    def basename(value: Any) -> str:
        return str(value).replace("\\", "/").split("/")[-1]

    image_bytes_by_path: dict[str, bytes] = {}
    for image_record in parquet_frame["image"]:
        path_value = image_record.get("path")
        binary = image_record.get("bytes")
        if path_value and binary:
            key = basename(path_value)
            if key in image_bytes_by_path and image_bytes_by_path[key] != binary:
                raise ValueError(f"La ruta {key} refiere a más de un contenido binario.")
            image_bytes_by_path[key] = binary

    exported = 0
    for record in inventory.to_dict(orient="records"):
        name = basename(record["image_path"])
        if name not in image_bytes_by_path:
            raise FileNotFoundError(f"No se encontró {name} dentro del Parquet.")
        array = preprocess_image(image_bytes_by_path[name], image_size=image_size, normalize=False)
        image = Image.fromarray(array, mode="RGB")
        class_dir = output_dir / str(record["class_name"])
        class_dir.mkdir(parents=True, exist_ok=True)
        image.save(class_dir / f"{record['row_id']}_{Path(name).stem}.png", format="PNG")
        exported += 1
    return exported
