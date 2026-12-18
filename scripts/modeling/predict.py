"""Predice la clase de una imagen usando el modelo guardado de Fase 3.

Ejemplos:
  python scripts/modeling/predict.py --image-path foto.jpg
  python scripts/modeling/predict.py --sha256 <hash> --parquet data/raw/train.parquet
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import joblib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from tapabocas.modeling.features import extract_features  # noqa: E402

LABEL_NAMES = {0: "WithMask", 1: "WithoutMask"}


def _read_image_bytes_from_path(image_path: Path) -> bytes:
    if not image_path.exists():
        raise FileNotFoundError(f"No existe la imagen: {image_path}")
    return image_path.read_bytes()


def _read_image_bytes_from_parquet(parquet_path: Path, sha256: str) -> bytes:
    import hashlib

    import pandas as pd

    if not parquet_path.exists():
        raise FileNotFoundError(f"No existe el Parquet: {parquet_path}")
    target = sha256.lower().strip()
    frame = pd.read_parquet(parquet_path, columns=["image"])
    for record_value in frame["image"]:
        record = record_value.as_py() if hasattr(record_value, "as_py") else record_value
        if not isinstance(record, dict):
            continue
        binary = record.get("bytes")
        if not isinstance(binary, (bytes, bytearray, memoryview)):
            continue
        digest = hashlib.sha256(bytes(binary)).hexdigest()
        if digest == target:
            return bytes(binary)
    raise ValueError(f"No se encontró una imagen con sha256={target} en {parquet_path}")


def _read_sample_from_test(test_csv: Path, parquet_path: Path, index: int) -> tuple[bytes, str, int | None]:
    import pandas as pd

    if not test_csv.exists():
        raise FileNotFoundError(f"No existe el archivo de test: {test_csv}")
    df = pd.read_csv(test_csv)
    if index < 0 or index >= len(df):
        raise IndexError(f"Índice fuera de rango: {index} (test tiene {len(df)} filas)")
    row = df.iloc[index]
    sha256 = str(row["image_sha256"]).lower().strip()
    true_label = int(row["label"]) if "label" in row and pd.notna(row["label"]) else None
    image_bytes = _read_image_bytes_from_parquet(parquet_path, sha256)
    source = f"test.csv fila {index} (sha256={sha256})"
    return image_bytes, source, true_label


def load_artifact(model_path: Path) -> dict:
    if not model_path.exists():
        raise FileNotFoundError(
            f"No existe el modelo: {model_path}. Ejecuta primero `python scripts/modeling/main.py`."
        )
    artifact = joblib.load(model_path)
    if not isinstance(artifact, dict) or "model" not in artifact:
        raise ValueError("El archivo de modelo no tiene el formato esperado.")
    return artifact


def predict_image(model, image_bytes: bytes, image_size: int) -> dict:
    features = extract_features(image_bytes, image_size=image_size).reshape(1, -1)
    pred = int(model.predict(features)[0])
    result: dict[str, object] = {
        "prediction": pred,
        "label": LABEL_NAMES.get(pred, str(pred)),
    }
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(features)[0]
        classes = list(getattr(model, "classes_", [0, 1]))
        result["probabilities"] = {
            LABEL_NAMES.get(int(c), str(int(c))): float(p) for c, p in zip(classes, proba)
        }
        result["confidence"] = float(np.max(proba))
    elif hasattr(model, "decision_function"):
        score = model.decision_function(features)
        score_value = float(np.ravel(score)[0])
        result["decision_score"] = score_value
        # Distancia signed al hiperplano (SVC): signo alineado con la clase predicha.
        result["confidence_note"] = "score de decision (no probabilidad calibrada)"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        type=Path,
        default=PROJECT_ROOT / "artifacts/modeling/selected_model.joblib",
        help="Ruta al modelo .joblib generado por scripts/modeling/main.py",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--image-path", type=Path, help="Ruta a una imagen local (jpg/png/etc.)")
    source.add_argument("--sha256", help="SHA-256 de una imagen del Parquet (para demo)")
    source.add_argument(
        "--sample-test",
        type=int,
        help="Índice (0-based) de una fila en data/processed/test.csv para demo rápida",
    )
    parser.add_argument(
        "--parquet",
        type=Path,
        default=PROJECT_ROOT / "data/raw/train.parquet",
        help="Parquet fuente (usado con --sha256 o --sample-test)",
    )
    parser.add_argument(
        "--test-csv",
        type=Path,
        default=PROJECT_ROOT / "data/processed/test.csv",
        help="CSV de test (usado con --sample-test)",
    )
    args = parser.parse_args()

    artifact = load_artifact(args.model.resolve())
    model = artifact["model"]
    image_size = int(artifact.get("image_size", 64))
    model_name = artifact.get("model_name", "modelo")

    true_label = None
    if args.image_path:
        image_bytes = _read_image_bytes_from_path(args.image_path.resolve())
        source_desc = str(args.image_path.resolve())
    elif args.sha256:
        image_bytes = _read_image_bytes_from_parquet(args.parquet.resolve(), args.sha256)
        source_desc = f"sha256={args.sha256.lower().strip()} ({args.parquet})"
    else:
        image_bytes, source_desc, true_label = _read_sample_from_test(
            args.test_csv.resolve(), args.parquet.resolve(), args.sample_test
        )

    result = predict_image(model, image_bytes, image_size=image_size)

    print(f"Modelo: {model_name}")
    print(f"Fuente: {source_desc}")
    if true_label is not None:
        print(f"Etiqueta real: {true_label} ({LABEL_NAMES.get(true_label, str(true_label))})")
    print(f"Prediccion: {result['prediction']} ({result['label']})")
    if "probabilities" in result:
        probs = result["probabilities"]
        probs_str = ", ".join(f"{k}={v:.4f}" for k, v in probs.items())
        print(f"Probabilidades: {probs_str}")
        print(f"Confianza: {result['confidence']:.4f}")
    elif "decision_score" in result:
        print(f"Decision score: {result['decision_score']:.6f}")
        print(f"Nota: {result['confidence_note']}")
    if true_label is not None:
        print(f"Correcta: {'si' if int(result['prediction']) == true_label else 'no'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from error
