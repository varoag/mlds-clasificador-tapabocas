"""Descriptores clásicos de imagen: HOG, LBP e histogramas de color RGB."""

from __future__ import annotations

import io
from typing import Sequence

import numpy as np
from PIL import Image, ImageOps


def image_bytes_to_arrays(image_bytes: bytes, image_size: int = 64) -> tuple[np.ndarray, np.ndarray]:
    """Convierte bytes a imagen RGB y gris, redimensionada con padding centrado.

    Returns:
        (rgb, gray), ambos `float32` en [0, 1], con forma `(image_size, image_size, 3)`
        y `(image_size, image_size)` respectivamente.
    """
    if not isinstance(image_bytes, (bytes, bytearray, memoryview)):
        raise TypeError("image_bytes debe contener bytes de una imagen.")
    if image_size < 16:
        raise ValueError("image_size debe ser >= 16 para calcular descriptores locales.")
    try:
        with Image.open(io.BytesIO(bytes(image_bytes))) as source:
            image = source.convert("RGB")
            resampling = getattr(Image, "Resampling", Image).LANCZOS
            image = ImageOps.pad(
                image,
                (image_size, image_size),
                method=resampling,
                color=(0, 0, 0),
                centering=(0.5, 0.5),
            )
            rgb = np.asarray(image, dtype=np.float32) / np.float32(255.0)
    except Exception as exc:  # Pillow expone varias excepciones según el formato dañado.
        raise ValueError(f"No se pudo decodificar una imagen: {exc}") from exc
    gray = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]).astype(
        np.float32
    )
    return rgb, gray


def _hog_descriptor(gray: np.ndarray, cell_size: int = 8, bins: int = 9) -> np.ndarray:
    """Calcula HOG con celdas y normalización local de bloques 2x2."""
    height, width = gray.shape
    cells_y, cells_x = height // cell_size, width // cell_size
    if cells_y < 2 or cells_x < 2:
        raise ValueError("La imagen es demasiado pequeña para HOG con bloques 2x2.")
    cropped = gray[: cells_y * cell_size, : cells_x * cell_size]
    grad_y, grad_x = np.gradient(cropped)
    magnitude = np.hypot(grad_x, grad_y)
    orientation = (np.degrees(np.arctan2(grad_y, grad_x)) % 180.0)
    bin_index = np.floor(orientation * bins / 180.0).astype(np.int32) % bins

    histograms = np.zeros((cells_y, cells_x, bins), dtype=np.float32)
    for cell_y in range(cells_y):
        y0, y1 = cell_y * cell_size, (cell_y + 1) * cell_size
        for cell_x in range(cells_x):
            x0, x1 = cell_x * cell_size, (cell_x + 1) * cell_size
            cell_bins = bin_index[y0:y1, x0:x1].ravel()
            cell_weights = magnitude[y0:y1, x0:x1].ravel()
            histograms[cell_y, cell_x] = np.bincount(
                cell_bins, weights=cell_weights, minlength=bins
            ).astype(np.float32)

    blocks: list[np.ndarray] = []
    epsilon = np.float32(1e-6)
    for y in range(cells_y - 1):
        for x in range(cells_x - 1):
            block = histograms[y : y + 2, x : x + 2].ravel()
            norm = np.sqrt(np.dot(block, block) + epsilon * epsilon)
            blocks.append(block / norm)
    return np.concatenate(blocks).astype(np.float32, copy=False)


def _lbp_histogram(gray: np.ndarray, bins: int = 256) -> np.ndarray:
    """Calcula un histograma normalizado de LBP de 8 vecinos (radio 1)."""
    center = gray[1:-1, 1:-1]
    neighbors = (
        gray[:-2, :-2],
        gray[:-2, 1:-1],
        gray[:-2, 2:],
        gray[1:-1, 2:],
        gray[2:, 2:],
        gray[2:, 1:-1],
        gray[2:, :-2],
        gray[1:-1, :-2],
    )
    codes = np.zeros(center.shape, dtype=np.uint8)
    for bit, neighbor in enumerate(neighbors):
        codes |= ((neighbor >= center).astype(np.uint8) << bit)
    histogram = np.bincount(codes.ravel(), minlength=bins).astype(np.float32)
    total = histogram.sum()
    if total > 0:
        histogram /= total
    return histogram


def _color_histograms(rgb: np.ndarray, bins: int = 16) -> np.ndarray:
    """Concatena histogramas normalizados por canal RGB."""
    parts = [
        np.histogram(rgb[:, :, channel], bins=bins, range=(0.0, 1.0))[0].astype(np.float32)
        for channel in range(3)
    ]
    normalized = [part / max(float(part.sum()), 1.0) for part in parts]
    return np.concatenate(normalized).astype(np.float32, copy=False)


def feature_names(image_size: int = 64, cell_size: int = 8, hog_bins: int = 9) -> list[str]:
    """Devuelve nombres estables en el mismo orden del vector de características."""
    cells = image_size // cell_size
    hog_count = max(cells - 1, 0) ** 2 * 4 * hog_bins
    names = [f"hog_{index:04d}" for index in range(hog_count)]
    names.extend(f"lbp_{index:03d}" for index in range(256))
    for channel in ("r", "g", "b"):
        names.extend(f"rgb_{channel}_{index:02d}" for index in range(16))
    return names


def extract_features(image_bytes: bytes, image_size: int = 64) -> np.ndarray:
    """Extrae HOG + LBP + histogramas RGB de una imagen como vector float32."""
    rgb, gray = image_bytes_to_arrays(image_bytes, image_size=image_size)
    vector = np.concatenate(
        [_hog_descriptor(gray), _lbp_histogram(gray), _color_histograms(rgb)]
    ).astype(np.float32, copy=False)
    if not np.isfinite(vector).all():
        raise ValueError("La extracción produjo valores NaN o infinitos.")
    return vector


def extract_feature_matrix(
    images: Sequence[bytes], image_size: int = 64
) -> tuple[np.ndarray, list[str]]:
    """Extrae una matriz `(n_imágenes, n_características)` y sus nombres."""
    if not images:
        raise ValueError("No hay imágenes para extraer características.")
    matrix = np.vstack([extract_features(image, image_size=image_size) for image in images])
    names = feature_names(image_size=image_size)
    if matrix.shape[1] != len(names):
        raise RuntimeError("Los nombres y la dimensión de las características no coinciden.")
    return matrix.astype(np.float32, copy=False), names
