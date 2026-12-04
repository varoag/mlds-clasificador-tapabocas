"""Pruebas de integración de los puntos de entrada con fixtures temporales."""

import hashlib
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _write_fixture_project(root: Path) -> None:
    inventory_dir = root / "data/interim"
    inventory_dir.mkdir(parents=True)
    rows = []
    for index in range(100):
        label = index % 2
        size = 224 if label == 0 else 105
        rows.append({
            "row_id": index,
            "image_path": f"{index}.png",
            "label": label,
            "class_name": "WithMask" if label == 0 else "WithoutMask",
            "width_px": size,
            "height_px": size,
            "mode": "RGB",
            "image_sha256": hashlib.sha256(f"integration-{index}".encode()).hexdigest(),
        })
    pd.DataFrame(rows).to_csv(inventory_dir / "inventory.csv", index=False)


def test_eda_and_preprocessing_entrypoints(tmp_path):
    _write_fixture_project(tmp_path)
    eda_script = PROJECT_ROOT / "scripts/eda/main.py"
    preprocessing_script = PROJECT_ROOT / "scripts/preprocessing/main.py"

    eda_result = subprocess.run(
        [sys.executable, str(eda_script), "--project-root", str(tmp_path)],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
    )
    assert eda_result.returncode == 0, eda_result.stderr
    assert (tmp_path / "reports/figures/class_distribution.png").is_file()
    assert (tmp_path / "reports/tables/eda_summary.json").is_file()
    assert (tmp_path / "docs/data/data_summary.md").is_file()

    preprocessing_result = subprocess.run(
        [sys.executable, str(preprocessing_script), "--project-root", str(tmp_path)],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
    )
    assert preprocessing_result.returncode == 0, preprocessing_result.stderr

    processed_dir = tmp_path / "data/processed"
    expected_files = [
        "clean_inventory.csv", "removed_records.csv",
        "quality_excluded_records.csv", "duplicate_records_removed.csv",
        "train.csv", "validation.csv", "test.csv", "preprocessing_summary.json",
    ]
    assert all((processed_dir / filename).is_file() for filename in expected_files)
    assert len(pd.read_csv(processed_dir / "train.csv")) == 70
    assert len(pd.read_csv(processed_dir / "validation.csv")) == 15
    assert len(pd.read_csv(processed_dir / "test.csv")) == 15
