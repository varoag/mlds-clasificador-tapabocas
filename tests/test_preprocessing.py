"""Pruebas de limpieza, transformaciones y división de datos."""

import hashlib
import io

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from tapabocas.preprocessing.cleaning import clean_inventory
from tapabocas.preprocessing.dataset_split import split_dataset
from tapabocas.preprocessing.transformations import preprocess_image


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def base_row(row_id: int, label: int, image_hash: str, image_path: str | None = None):
    return {
        "row_id": row_id,
        "image_path": image_path or f"{row_id}.png",
        "label": label,
        "class_name": "WithMask" if label == 0 else "WithoutMask",
        "width_px": 64,
        "height_px": 64,
        "mode": "RGB",
        "image_sha256": image_hash,
    }


def test_cleaning_removes_exact_duplicates_and_conflict_groups():
    shared = digest("duplicated")
    conflict = digest("conflict")
    frame = pd.DataFrame([
        base_row(1, 0, shared),
        base_row(2, 0, shared),
        base_row(3, 1, digest("unique")),
        base_row(4, 0, conflict),
        base_row(5, 1, conflict),
        {**base_row(6, 7, digest("bad-label")), "class_name": "Unknown"},
    ])
    result = clean_inventory(frame)
    assert len(result.clean_inventory) == 2
    assert len(result.duplicate_records_removed) == 1
    assert len(result.quality_excluded_records) == 3
    assert result.summary["conflicting_hash_groups"] == 1
    assert result.clean_inventory["image_sha256"].is_unique


def test_split_is_reproducible_stratified_and_group_disjoint(sample_inventory):
    # Crear un duplicado de hash para comprobar que no atraviesa particiones.
    duplicated_row = sample_inventory.iloc[[0]].copy()
    duplicated_row.loc[:, "row_id"] = 1000
    duplicated_row.loc[:, "image_path"] = "same-image-copy.png"
    frame = pd.concat([sample_inventory, duplicated_row], ignore_index=True)
    splits = split_dataset(frame, random_state=42)
    hashes = {name: set(part.image_sha256) for name, part in splits.items()}
    assert not hashes["train"] & hashes["validation"]
    assert not hashes["train"] & hashes["test"]
    assert not hashes["validation"] & hashes["test"]
    assert sum(len(part) for part in splits.values()) == len(frame)
    second = split_dataset(frame, random_state=42)
    assert [splits[name].row_id.tolist() for name in splits] == [
        second[name].row_id.tolist() for name in second
    ]


def test_split_rejects_conflicting_labels_for_same_hash():
    shared = digest("same-content")
    frame = pd.DataFrame([
        base_row(1, 0, shared),
        base_row(2, 1, shared),
        base_row(3, 0, digest("a")),
        base_row(4, 1, digest("b")),
    ])
    with pytest.raises(ValueError, match="etiquetas contradictorias"):
        split_dataset(frame)


def test_image_transformation_returns_normalized_rgb_array():
    image = Image.new("RGBA", (20, 10), (255, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    result = preprocess_image(buffer.getvalue(), image_size=16, normalize=True)
    assert result.shape == (16, 16, 3)
    assert result.dtype == np.float32
    assert float(result.min()) >= 0.0
    assert float(result.max()) <= 1.0


def test_image_transformation_rejects_invalid_size():
    with pytest.raises(ValueError):
        preprocess_image(b"invalid", image_size=0)


def test_export_processed_images_creates_rgb_pngs(tmp_path):
    from tapabocas.preprocessing.transformations import export_processed_images

    image = Image.new("RGB", (24, 18), (0, 128, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    records = pd.DataFrame([base_row(10, 0, digest("export"), "face.png")])
    parquet_frame = pd.DataFrame([{"image": {"bytes": buffer.getvalue(), "path": "face.png"}, "label": 0}])

    exported = export_processed_images(records, parquet_frame, tmp_path, image_size=32)
    output_files = list((tmp_path / "WithMask").glob("*.png"))
    assert exported == 1
    assert len(output_files) == 1
    with Image.open(output_files[0]) as result:
        assert result.mode == "RGB"
        assert result.size == (32, 32)
