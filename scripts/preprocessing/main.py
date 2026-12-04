"""Punto de entrada del flujo de limpieza, división y exportación opcional."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from tapabocas.preprocessing.cleaning import (  # noqa: E402
    clean_inventory,
    combine_removed_records,
)
from tapabocas.preprocessing.dataset_split import split_dataset, split_summary  # noqa: E402
from tapabocas.preprocessing.transformations import export_processed_images  # noqa: E402


def _is_binary_parquet(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return file.read(4) == b"PAR1"


def run_preprocessing(
    project_root: Path,
    inventory_path: Path | None = None,
    parquet_path: Path | None = None,
    export_images: bool = False,
    image_size: int = 128,
    random_state: int = 42,
) -> dict:
    """Limpia el inventario, crea particiones y persiste los reportes."""
    project_root = Path(project_root).resolve()
    inventory_path = inventory_path or project_root / "data/interim/inventory.csv"
    parquet_path = parquet_path or project_root / "data/raw/train.parquet"
    processed_dir = project_root / "data/processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    if not inventory_path.is_file():
        raise FileNotFoundError(f"No se encontró el inventario: {inventory_path}")

    inventory = pd.read_csv(inventory_path)
    cleaning = clean_inventory(inventory)
    clean = cleaning.clean_inventory
    if clean.empty:
        raise ValueError("La limpieza no dejó registros aptos para particionar.")

    splits = split_dataset(clean, random_state=random_state)
    clean.to_csv(processed_dir / "clean_inventory.csv", index=False)
    cleaning.quality_excluded_records.to_csv(
        processed_dir / "quality_excluded_records.csv", index=False
    )
    cleaning.duplicate_records_removed.to_csv(
        processed_dir / "duplicate_records_removed.csv", index=False
    )
    removed = combine_removed_records(
        cleaning.quality_excluded_records, cleaning.duplicate_records_removed
    )
    removed.to_csv(processed_dir / "removed_records.csv", index=False)
    for split_name, frame in splits.items():
        frame.to_csv(processed_dir / f"{split_name}.csv", index=False)

    exported_images = None
    if export_images:
        if not _is_binary_parquet(parquet_path):
            raise FileNotFoundError(
                "Se solicitó --export-images, pero train.parquet no está disponible como Parquet binario."
            )
        parquet_frame = pd.read_parquet(parquet_path)
        exported_images = {}
        for split_name, frame in splits.items():
            output_dir = processed_dir / "images" / split_name
            exported_images[split_name] = export_processed_images(
                frame, parquet_frame, output_dir, image_size=image_size
            )

    summary = {
        "seed": random_state,
        "source_inventory": str(inventory_path),
        "source_parquet": str(parquet_path),
        "cleaning": cleaning.summary,
        "splits": split_summary(splits),
        "total_split_records": int(sum(len(frame) for frame in splits.values())),
        "hash_leakage_checks": {
            "train_validation_disjoint": not bool(
                set(splits["train"]["image_sha256"]) & set(splits["validation"]["image_sha256"])
            ),
            "train_test_disjoint": not bool(
                set(splits["train"]["image_sha256"]) & set(splits["test"]["image_sha256"])
            ),
            "validation_test_disjoint": not bool(
                set(splits["validation"]["image_sha256"]) & set(splits["test"]["image_sha256"])
            ),
        },
        "image_export": {
            "enabled": bool(export_images),
            "image_size": image_size if export_images else None,
            "exported_images_by_split": exported_images,
        },
        "outputs": [
            "clean_inventory.csv", "quality_excluded_records.csv",
            "duplicate_records_removed.csv", "removed_records.csv",
            "train.csv", "validation.csv", "test.csv",
            "preprocessing_summary.json",
        ],
    }
    with (processed_dir / "preprocessing_summary.json").open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2, ensure_ascii=False)

    print("Preprocesamiento completado.")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"Resultados: {processed_dir}")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Limpia y divide el inventario de imágenes.")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--inventory", type=Path, default=None)
    parser.add_argument("--parquet", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--export-images", action="store_true")
    parser.add_argument("--image-size", type=int, default=128)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_preprocessing(
        args.project_root, args.inventory, args.parquet,
        export_images=args.export_images, image_size=args.image_size,
        random_state=args.seed,
    )
