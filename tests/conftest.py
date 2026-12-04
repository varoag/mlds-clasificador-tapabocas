"""Fixtures reutilizables para pruebas unitarias."""

import hashlib

import pandas as pd
import pytest


def make_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@pytest.fixture
def sample_inventory():
    rows = []
    for index in range(40):
        label = index % 2
        rows.append(
            {
                "row_id": index,
                "image_path": f"{index}.png",
                "label": label,
                "class_name": "WithMask" if label == 0 else "WithoutMask",
                "width_px": 100 + label * 20,
                "height_px": 100 + label * 20,
                "mode": "RGB",
                "image_sha256": make_hash(f"image-{index}"),
            }
        )
    return pd.DataFrame(rows)
