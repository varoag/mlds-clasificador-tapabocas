"""Entrena y compara modelos para la clasificación de tapabocas."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier

# Permite ejecutar `python scripts/modeling/main.py` tras instalar el paquete en editable.
from tapabocas.modeling.dataset import (
    load_parquet_images,
    load_split_manifests,
    materialize_split,
)
from tapabocas.modeling.evaluation import calculate_metrics, resolution_group_metrics
from tapabocas.modeling.features import extract_feature_matrix
from tapabocas.modeling.pipelines import build_random_forest_pipeline, build_svc_pipeline
from tapabocas.modeling.reporting import write_reports


def _fit_predict(model, x_train, y_train, x_eval):
    model.fit(x_train, y_train)
    return model.predict(x_eval)


def main() -> int:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=project_root, help="Raíz del repositorio")
    parser.add_argument("--parquet", type=Path, default=None, help="Ruta a train.parquet")
    parser.add_argument("--processed-dir", type=Path, default=None, help="Carpeta de CSV de particiones")
    parser.add_argument("--output-dir", type=Path, default=None, help="Carpeta de reportes")
    parser.add_argument("--image-size", type=int, default=64, help="Tamaño cuadrado de imagen")
    parser.add_argument("--top-k", type=int, default=256, help="Máximo de características seleccionadas")
    parser.add_argument("--seed", type=int, default=42, help="Semilla de aleatoriedad")
    args = parser.parse_args()

    root = args.root.resolve()
    parquet_path = (args.parquet or root / "data/raw/train.parquet").resolve()
    processed_dir = (args.processed_dir or root / "data/processed").resolve()
    output_dir = (args.output_dir or root / "reports/modeling").resolve()
    docs_dir = root / "docs/modeling"
    artifacts_dir = root / "artifacts/modeling"

    print("[1/6] Leyendo particiones y verificando hashes...")
    manifests = load_split_manifests(processed_dir)
    print("[2/6] Leyendo imágenes binarias del Parquet...")
    bytes_by_hash, labels_by_hash = load_parquet_images(parquet_path)

    split_data = {}
    for split_name, manifest in manifests.items():
        image_bytes, labels, metadata = materialize_split(
            manifest, bytes_by_hash, labels_by_hash, split_name
        )
        split_data[split_name] = (image_bytes, labels, metadata)

    print("[3/6] Extrayendo HOG, LBP e histogramas RGB...")
    features = {}
    feature_names = None
    for split_name, (image_bytes, _, _) in split_data.items():
        matrix, names = extract_feature_matrix(image_bytes, image_size=args.image_size)
        if feature_names is None:
            feature_names = names
        elif names != feature_names:
            raise RuntimeError("La estructura de características cambió entre particiones.")
        features[split_name] = matrix
        print(f"  {split_name}: {matrix.shape[0]} imágenes x {matrix.shape[1]} características")

    x_train, y_train, _ = features["train"], split_data["train"][1], split_data["train"][2]
    x_val, y_val, _ = features["validation"], split_data["validation"][1], split_data["validation"][2]
    x_test, y_test, test_meta = features["test"], split_data["test"][1], split_data["test"][2]

    print("[4/6] Entrenando baseline y modelos en train; comparando en validation...")
    validation_results = {}
    baseline = DummyClassifier(strategy="prior")
    baseline.fit(np.zeros((len(y_train), 1)), y_train)
    validation_results["baseline_dummy_prior"] = calculate_metrics(
        y_val, baseline.predict(np.zeros((len(y_val), 1)))
    )

    effective_top_k = min(args.top_k, x_train.shape[1])
    if effective_top_k < 1:
        raise ValueError("No hay características utilizables para entrenar.")
    candidate_builders = {
        "svc_rbf_anova": lambda: build_svc_pipeline(effective_top_k, args.seed),
        "random_forest_extratrees_selection": lambda: build_random_forest_pipeline(
            effective_top_k, args.seed
        ),
    }
    for name, builder in candidate_builders.items():
        model = builder()
        predictions = _fit_predict(model, x_train, y_train, x_val)
        validation_results[name] = calculate_metrics(y_val, predictions)

    selected_model_name = max(
        candidate_builders,
        key=lambda name: (
            validation_results[name]["f1_macro"],
            validation_results[name]["balanced_accuracy"],
        ),
    )
    print(f"  Modelo elegido por validation: {selected_model_name}")

    print("[5/6] Reentrenando en train+validation y evaluando test una sola vez...")
    output_dir.mkdir(parents=True, exist_ok=True)
    x_train_val = np.vstack([x_train, x_val])
    y_train_val = np.concatenate([y_train, y_val])
    comparison_rows = []
    metric_payload = {"validation": validation_results, "test": {}}
    for name, metrics in validation_results.items():
        comparison_rows.append({"model": name, "split": "validation", **{
            key: metrics[key] for key in ["accuracy", "balanced_accuracy", "precision_macro", "recall_macro", "f1_macro"]
        }})

    baseline_final = DummyClassifier(strategy="prior")
    baseline_final.fit(np.zeros((len(y_train_val), 1)), y_train_val)
    test_predictions = {
        "baseline_dummy_prior": baseline_final.predict(np.zeros((len(y_test), 1)))
    }
    final_models = {}
    for name, builder in candidate_builders.items():
        model = builder()
        model.fit(x_train_val, y_train_val)
        test_predictions[name] = model.predict(x_test)
        final_models[name] = model

    for name, predictions in test_predictions.items():
        metrics = calculate_metrics(y_test, predictions)
        metric_payload["test"][name] = metrics
        comparison_rows.append({"model": name, "split": "test", **{
            key: metrics[key] for key in ["accuracy", "balanced_accuracy", "precision_macro", "recall_macro", "f1_macro"]
        }})

    selected_model = final_models[selected_model_name]
    selector = selected_model.named_steps["selection"]
    selected_mask = selector.get_support()
    selected_names = [name for name, keep in zip(feature_names, selected_mask, strict=True) if keep]
    final_predictions = test_predictions[selected_model_name]
    pd.DataFrame(
        {
            "image_sha256": test_meta["image_sha256"],
            "y_true": y_test,
            "y_pred": final_predictions,
            "correct": y_test == final_predictions,
        }
    ).to_csv(output_dir / "predictions_test.csv", index=False)
    resolution_rows = resolution_group_metrics(test_meta, y_test, final_predictions)
    metric_payload["selected_model"] = selected_model_name
    metric_payload["test_resolution_groups"] = resolution_rows
    metric_payload["configuration"] = {
        "image_size": args.image_size,
        "top_k": effective_top_k,
        "seed": args.seed,
        "feature_families": ["HOG", "LBP", "RGB histograms"],
        "training_rows": int(len(y_train)),
        "validation_rows": int(len(y_val)),
        "test_rows": int(len(y_test)),
    }

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": selected_model,
            "model_name": selected_model_name,
            "feature_names": feature_names,
            "selected_features": selected_names,
            "image_size": args.image_size,
            "classes": [0, 1],
            "label_names": {0: "WithMask", 1: "WithoutMask"},
        },
        artifacts_dir / "selected_model.joblib",
    )
    print("[6/6] Escribiendo tablas, gráfico e informes...")
    write_reports(
        output_dir=output_dir,
        docs_dir=docs_dir,
        comparison_rows=comparison_rows,
        metric_payload=metric_payload,
        selected_model=selected_model_name,
        selected_features=selected_names,
        resolution_rows=resolution_rows,
        image_size=args.image_size,
        top_k=effective_top_k,
        seed=args.seed,
    )
    print(json.dumps({"selected_model": selected_model_name, "test": metric_payload["test"][selected_model_name]}, ensure_ascii=False, indent=2))
    print(f"Reportes: {output_dir}")
    print(f"Modelo: {artifacts_dir / 'selected_model.joblib'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, ValueError, TypeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from error
