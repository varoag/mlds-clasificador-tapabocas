"""Punto de entrada del análisis exploratorio del proyecto."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from tapabocas.eda.data_quality import (  # noqa: E402
    duplicate_hash_report,
    missing_values_report,
    validate_image_records,
    validate_inventory,
    validate_parquet_inventory_alignment,
)
from tapabocas.eda.dataset_analysis import (  # noqa: E402
    class_distribution,
    class_imbalance,
    dataset_overview,
    descriptive_statistics,
    resolution_distribution,
)
from tapabocas.eda.image_analysis import (  # noqa: E402
    plot_aspect_ratio,
    plot_class_distribution,
    plot_color_modes,
    plot_duplicate_hashes,
    plot_image_dimensions,
    plot_image_samples,
    plot_missing_values,
    plot_resolution_distribution,
)


def _is_binary_parquet(path: Path) -> bool:
    """Comprueba la firma PAR1 y evita leer un puntero Git LFS como Parquet."""
    if not path.is_file():
        return False
    with path.open("rb") as file:
        header = file.read(200)
    return header[:4] == b"PAR1"


def _json_safe(value: Any) -> Any:
    """Convierte objetos frecuentes de pandas/numpy a tipos JSON estrictos."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        value = value.item()
    try:
        if value is None or bool(pd.isna(value)):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _markdown_table(dataframe: pd.DataFrame) -> str:
    """Construye una tabla Markdown sin dependencia opcional de tabulate."""
    if dataframe.empty:
        return "Sin datos disponibles."
    frame = dataframe.copy().fillna("")
    headers = [str(column) for column in frame.columns]
    rows = [[str(value) for value in row] for row in frame.itertuples(index=False, name=None)]
    widths = [max(len(headers[index]), *(len(row[index]) for row in rows)) for index in range(len(headers))]
    header_line = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    separator = "| " + " | ".join("-" * widths[i] for i in range(len(headers))) + " |"
    body = ["| " + " | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) + " |" for row in rows]
    return "\n".join([header_line, separator, *body])


def _write_summary_markdown(
    output_path: Path,
    overview: dict,
    distribution: pd.DataFrame,
    statistics: pd.DataFrame,
    resolution_counts: pd.DataFrame,
    quality: dict,
    image_integrity: dict | None,
) -> None:
    """Genera el resumen Markdown desde los resultados calculados."""
    counts = distribution["count"].to_dict()
    percentages = distribution["percentage"].to_dict()
    duplicate_metrics = quality["duplicate_hashes"]
    lines = [
        "# Resumen del análisis exploratorio de datos",
        "",
        "> Este documento se genera mediante `python scripts/eda/main.py`. "
        "Las cifras reflejan los archivos fuente encontrados en esta ejecución.",
        "",
        "## 1. Resumen ejecutivo",
        "",
        f"El inventario contiene **{overview['records']:,} registros**. "
        f"Se identificaron {counts.get('WithMask', 0):,} imágenes WithMask "
        f"({percentages.get('WithMask', 0):.2f} %) y {counts.get('WithoutMask', 0):,} imágenes WithoutMask "
        f"({percentages.get('WithoutMask', 0):.2f} %).",
        "",
        "## 2. Distribución de clases",
        "",
        "| Clase | Registros | Porcentaje |",
        "|---|---:|---:|",
    ]
    for class_name in ["WithMask", "WithoutMask"]:
        lines.append(
            f"| {class_name} | {counts.get(class_name, 0):,} | {percentages.get(class_name, 0):.2f} % |"
        )
    lines.extend(["", "![Distribución de clases](../../reports/figures/class_distribution.png)", ""])

    lines.extend([
        "## 3. Estadísticas de dimensiones",
        "",
        _markdown_table(statistics.round(3)) if not statistics.empty else "No hay estadísticas de dimensiones disponibles.",
        "",
        "![Distribución de dimensiones](../../reports/figures/image_dimensions_distribution.png)",
        "",
        "![Proporción de aspecto](../../reports/figures/image_aspect_ratio.png)",
        "",
        "## 4. Distribución por rangos de resolución",
        "",
        _markdown_table(resolution_counts.reset_index()),
        "",
        "![Rangos de resolución](../../reports/figures/resolution_distribution.png)",
        "",
        "## 5. Modos de color",
        "",
        "Los conteos por modo se guardan en `reports/tables/color_modes.csv` y la figura en `reports/figures/image_color_modes.png`.",
        "",
        "## 6. Calidad, faltantes y duplicados",
        "",
        f"- Registros: {quality['records']:,}.",
        f"- Etiquetas inválidas: {quality['invalid_labels']}.",
        f"- Inconsistencias etiqueta/clase: {quality['label_class_mismatches']}.",
        f"- Dimensiones inválidas: {quality['invalid_dimensions']}.",
        f"- SHA-256 inválidos o faltantes: {quality['invalid_sha256']}.",
        f"- Rutas vacías: {quality['blank_image_paths']}.",
        f"- Grupos hash repetidos: {duplicate_metrics['repeated_hash_groups']}.",
        f"- Registros en grupos duplicados: {duplicate_metrics['records_in_duplicate_groups']}.",
        f"- Registros adicionales por duplicidad: {duplicate_metrics['additional_duplicate_records']}.",
        f"- Grupos hash con conflicto de etiqueta: {duplicate_metrics['hash_groups_with_label_conflicts']}.",
        "",
        "![Valores faltantes](../../reports/figures/missing_values.png)",
        "",
        "![Frecuencia de duplicados](../../reports/figures/duplicate_hashes.png)",
    ])
    if image_integrity is not None:
        lines.extend([
            "",
            "## 7. Integridad de las imágenes binarias",
            "",
            f"- Total inspeccionado: {image_integrity['total']:,}.",
            f"- Imágenes válidas: {image_integrity['valid']:,}.",
            f"- Imágenes inválidas: {image_integrity['invalid']:,}.",
            f"- Formatos: `{image_integrity['formats']}`.",
            f"- Modos: `{image_integrity['modes']}`.",
            "- La comparación de ruta/etiqueta/dimensiones y SHA-256 se encuentra en `reports/tables/parquet_inventory_alignment.json`.",
            "",
            "![Muestras reales](../../reports/figures/image_samples.png)",
        ])
    else:
        lines.extend([
            "",
            "## 7. Integridad de las imágenes binarias",
            "",
            "No se ejecutó porque el Parquet binario no está disponible. La inspección de metadatos del inventario sí se realizó.",
        ])
    lines.extend([
        "",
        "## 8. Hallazgos e implicaciones",
        "",
        "Interprete la diferencia entre clases y resolución como posible asociación espuria. "
        "La distribución global de clases no garantiza que las condiciones visuales estén balanceadas.",
        "Conserve las imágenes originales y evalúe las métricas por subgrupos de resolución en fases posteriores.",
        "Si el escenario final recibe fotografías móviles completas, podría requerirse detección de rostros antes de clasificar.",
        "",
        "## 9. Archivos derivados",
        "",
        "Las tablas CSV/JSON están en `reports/tables/`; las figuras PNG, en `reports/figures/`.",
        "",
    ])
    output_path.write_text("\n".join(lines), encoding="utf-8")


def run_eda(project_root: Path, inventory_path: Path | None = None, parquet_path: Path | None = None) -> dict:
    """Ejecuta el EDA y persiste sus resultados en el repositorio."""
    project_root = Path(project_root).resolve()
    inventory_path = inventory_path or project_root / "data/interim/inventory.csv"
    parquet_path = parquet_path or project_root / "data/raw/train.parquet"
    figures_dir = project_root / "reports/figures"
    tables_dir = project_root / "reports/tables"
    docs_data_dir = project_root / "docs/data"
    for directory in (figures_dir, tables_dir, docs_data_dir):
        directory.mkdir(parents=True, exist_ok=True)

    if not inventory_path.is_file():
        raise FileNotFoundError(f"No se encontró el inventario: {inventory_path}")
    inventory = pd.read_csv(inventory_path)
    overview = dataset_overview(inventory)
    distribution = class_distribution(inventory)
    statistics = descriptive_statistics(inventory)
    resolution_counts = resolution_distribution(inventory)
    missing_report = missing_values_report(inventory)
    quality = validate_inventory(inventory)
    duplicate_groups, duplicate_metrics = duplicate_hash_report(inventory)
    quality["duplicate_hashes"] = duplicate_metrics

    color_modes = pd.crosstab(inventory["class_name"], inventory["mode"])
    distribution.to_csv(tables_dir / "class_distribution.csv")
    statistics.to_csv(tables_dir / "descriptive_statistics.csv")
    resolution_counts.to_csv(tables_dir / "resolution_distribution.csv")
    missing_report.to_csv(tables_dir / "missing_values.csv")
    color_modes.to_csv(tables_dir / "color_modes.csv")
    duplicate_groups.to_csv(tables_dir / "duplicate_hash_groups.csv", index=False)
    pd.DataFrame([duplicate_metrics]).to_csv(tables_dir / "duplicate_hash_metrics.csv", index=False)

    # Figuras calculadas exclusivamente con observaciones reales.
    plot_class_distribution(distribution, figures_dir / "class_distribution.png")
    plot_image_dimensions(inventory, figures_dir / "image_dimensions_distribution.png")
    plot_aspect_ratio(inventory, figures_dir / "image_aspect_ratio.png")
    plot_color_modes(inventory, figures_dir / "image_color_modes.png")
    plot_duplicate_hashes(inventory, figures_dir / "duplicate_hashes.png")
    plot_missing_values(missing_report, figures_dir / "missing_values.png")
    plot_resolution_distribution(resolution_counts, figures_dir / "resolution_distribution.png")

    image_integrity = None
    alignment = None
    if _is_binary_parquet(parquet_path):
        try:
            parquet_frame = pd.read_parquet(parquet_path)
        except ImportError as error:
            raise RuntimeError("Para leer train.parquet instale pyarrow: pip install pyarrow") from error
        if "image" not in parquet_frame.columns or "label" not in parquet_frame.columns:
            raise ValueError("El Parquet no contiene las columnas esperadas image y label.")
        image_integrity = validate_image_records(
            record for record in parquet_frame["image"]
        )
        image_integrity["invalid_records"].to_csv(tables_dir / "image_integrity_errors.csv", index=False)
        alignment = validate_parquet_inventory_alignment(inventory, parquet_frame)
        with (tables_dir / "parquet_inventory_alignment.json").open("w", encoding="utf-8") as file:
            json.dump(_json_safe(alignment), file, indent=2, ensure_ascii=False)
        plot_image_samples(inventory, parquet_frame, figures_dir / "image_samples.png")
    else:
        print(
            "AVISO: train.parquet no está disponible como Parquet binario (firma PAR1). "
            "Se omiten integridad binaria y muestras reales; el EDA del inventario sí se completó."
        )

    serializable_quality = {key: value for key, value in quality.items() if key != "duplicate_hash_groups"}
    summary_payload = {
        "overview": overview,
        "class_distribution": distribution.reset_index().to_dict(orient="records"),
        "class_imbalance": class_imbalance(inventory),
        "quality": serializable_quality,
        "image_integrity": (
            {key: value for key, value in image_integrity.items() if key not in {"invalid_records", "dimensions"}}
            if image_integrity is not None else None
        ),
        "parquet_inventory_alignment": alignment,
    }
    with (tables_dir / "eda_summary.json").open("w", encoding="utf-8") as file:
        json.dump(_json_safe(summary_payload), file, indent=2, ensure_ascii=False)

    _write_summary_markdown(
        docs_data_dir / "data_summary.md", overview, distribution, statistics,
        resolution_counts, quality, image_integrity,
    )
    print("EDA completado.")
    print(f"Registros: {len(inventory):,}")
    print(distribution.to_string())
    print(f"Figuras: {figures_dir}")
    print(f"Tablas: {tables_dir}")
    print(f"Resumen: {docs_data_dir / 'data_summary.md'}")
    return summary_payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejecuta el análisis exploratorio de datos.")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--inventory", type=Path, default=None)
    parser.add_argument("--parquet", type=Path, default=None)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    run_eda(arguments.project_root, arguments.inventory, arguments.parquet)
