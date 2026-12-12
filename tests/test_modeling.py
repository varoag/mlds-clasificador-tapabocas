"""Pruebas unitarias pequeñas; no representan métricas del dataset del proyecto."""

from __future__ import annotations

import io

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from tapabocas.modeling.dataset import load_split_manifests
from tapabocas.modeling.features import extract_feature_matrix, extract_features
from tapabocas.modeling.pipelines import build_random_forest_pipeline, build_svc_pipeline


def _png_bytes(color: tuple[int, int, int]) -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (48, 48), color=color).save(stream, format="PNG")
    return stream.getvalue()


def test_feature_vector_is_finite_and_consistent() -> None:
    vector = extract_features(_png_bytes((120, 80, 30)), image_size=64)
    assert vector.dtype == np.float32
    assert vector.ndim == 1
    assert vector.size > 300
    assert np.isfinite(vector).all()


def test_feature_matrix_has_one_row_per_image() -> None:
    matrix, names = extract_feature_matrix(
        [_png_bytes((0, 0, 0)), _png_bytes((255, 255, 255))], image_size=64
    )
    assert matrix.shape[0] == 2
    assert matrix.shape[1] == len(names)
    assert matrix.dtype == np.float32


def test_feature_extraction_rejects_invalid_image() -> None:
    with pytest.raises(ValueError, match="No se pudo decodificar"):
        extract_features(b"not-an-image", image_size=64)


def test_feature_extraction_rejects_small_size() -> None:
    with pytest.raises(ValueError, match="image_size debe ser >= 16"):
        extract_features(_png_bytes((20, 30, 40)), image_size=8)


def test_pipeline_builders_include_distinct_selection_methods() -> None:
    svc = build_svc_pipeline(top_k=10)
    forest = build_random_forest_pipeline(top_k=10)
    assert svc.named_steps["selection"].__class__.__name__ == "SelectKBest"
    assert forest.named_steps["selection"].__class__.__name__ == "SelectFromModel"


def test_split_loader_rejects_hash_overlap(tmp_path) -> None:
    data = pd.DataFrame({"image_sha256": ["a" * 64, "b" * 64], "label": [0, 1]})
    data.iloc[[0]].to_csv(tmp_path / "train.csv", index=False)
    data.iloc[[1]].to_csv(tmp_path / "validation.csv", index=False)
    data.iloc[[0]].to_csv(tmp_path / "test.csv", index=False)
    with pytest.raises(ValueError, match="Fuga de datos"):
        load_split_manifests(tmp_path)
