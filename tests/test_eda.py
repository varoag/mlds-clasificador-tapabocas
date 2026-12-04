import pandas as pd
"""Pruebas de funciones del análisis exploratorio."""

from tapabocas.eda.data_quality import duplicate_hash_report, missing_values_report, validate_inventory
from tapabocas.eda.dataset_analysis import class_distribution, resolution_distribution


def test_class_distribution_has_expected_counts(sample_inventory):
    distribution = class_distribution(sample_inventory)
    assert distribution.loc["WithMask", "count"] == 20
    assert distribution.loc["WithoutMask", "count"] == 20
    assert distribution["percentage"].sum() == 100.0


def test_resolution_distribution_counts_all_rows(sample_inventory):
    table = resolution_distribution(sample_inventory)
    assert int(table.to_numpy().sum()) == len(sample_inventory)


def test_missing_values_report_detects_null_and_blank(sample_inventory):
    sample_inventory.loc[0, "image_path"] = " "
    sample_inventory.loc[1, "mode"] = None
    report = missing_values_report(sample_inventory)
    assert report.loc["image_path", "missing_count"] == 1
    assert report.loc["mode", "missing_count"] == 1


def test_duplicate_hash_report_reconciles_counts(sample_inventory):
    sample_inventory.loc[1, "image_sha256"] = sample_inventory.loc[0, "image_sha256"]
    groups, metrics = duplicate_hash_report(sample_inventory)
    assert len(groups) == 1
    assert metrics["repeated_hash_groups"] == 1
    assert metrics["records_in_duplicate_groups"] == 2
    assert metrics["additional_duplicate_records"] == 1


def test_validate_inventory_reports_no_basic_issues(sample_inventory):
    report = validate_inventory(sample_inventory)
    assert report["invalid_labels"] == 0
    assert report["label_class_mismatches"] == 0
    assert report["invalid_dimensions"] == 0
    assert report["invalid_sha256"] == 0


def test_parquet_inventory_alignment_compares_path_label_and_dimensions(sample_inventory):
    import io

    from PIL import Image

    from tapabocas.eda.data_quality import validate_parquet_inventory_alignment

    image = Image.new("RGB", (120, 120), (255, 0, 0))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    inventory = sample_inventory.iloc[[0]].copy()
    inventory.loc[:, "image_path"] = "0.png"
    inventory.loc[:, "width_px"] = 120
    inventory.loc[:, "height_px"] = 120
    import hashlib
    inventory.loc[:, "image_sha256"] = hashlib.sha256(buffer.getvalue()).hexdigest()
    parquet = pd.DataFrame([{
        "image": {"bytes": buffer.getvalue(), "path": "data/0.png"},
        "label": 0,
    }])
    result = validate_parquet_inventory_alignment(inventory, parquet)
    assert result["matching_path_multiset"] is True
    assert result["matching_path_and_label_multiset"] is True
    assert result["dimension_mismatch_count"] == 0
    assert result["image_sha256_mismatch_count"] == 0
