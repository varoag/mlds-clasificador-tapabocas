"""Casos límite del limpiador."""

import hashlib

import pandas as pd

from tapabocas.preprocessing.cleaning import clean_inventory


def test_cleaning_flags_missing_hash_and_invalid_dimensions():
    valid_hash = hashlib.sha256(b"valid").hexdigest()
    frame = pd.DataFrame([
        {"row_id": 1, "image_path": "a.png", "label": 0, "class_name": "WithMask", "width_px": 20, "height_px": 20, "mode": "RGB", "image_sha256": valid_hash},
        {"row_id": 2, "image_path": "b.png", "label": 1, "class_name": "WithoutMask", "width_px": 0, "height_px": 20, "mode": "RGB", "image_sha256": None},
    ])
    result = clean_inventory(frame)
    assert len(result.clean_inventory) == 1
    reasons = result.quality_excluded_records.iloc[0]["exclusion_reason"]
    assert "invalid_width_px" in reasons
    assert "invalid_image_sha256" in reasons


def test_empty_removed_records_has_a_stable_schema(sample_inventory):
    from tapabocas.preprocessing.cleaning import combine_removed_records

    result = clean_inventory(sample_inventory)
    combined = combine_removed_records(
        result.quality_excluded_records,
        result.duplicate_records_removed,
    )
    assert combined.empty
    assert "removal_reason" in combined.columns
    assert "image_sha256" in combined.columns
