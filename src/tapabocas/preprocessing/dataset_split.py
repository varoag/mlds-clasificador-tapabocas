"""División estratificada por grupos de SHA-256 para evitar fuga por duplicados."""

from __future__ import annotations

from typing import Mapping

import pandas as pd
from sklearn.model_selection import train_test_split


def split_dataset(
    dataframe: pd.DataFrame,
    train_ratio: float = 0.70,
    validation_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42,
    group_column: str = "image_sha256",
    label_column: str = "label",
) -> dict[str, pd.DataFrame]:
    """Divide por grupo hash y estratifica por etiqueta en dos etapas.

    Primero separa train del 30 % temporal; después divide ese bloque en validation
    y test. Todos los registros con el mismo SHA-256 reciben la misma partición.
    """
    ratios = (train_ratio, validation_ratio, test_ratio)
    if any(ratio <= 0 for ratio in ratios) or abs(sum(ratios) - 1.0) > 1e-8:
        raise ValueError("Las proporciones deben ser positivas y sumar 1.0.")
    missing = {group_column, label_column} - set(dataframe.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas para dividir: {sorted(missing)}")
    if dataframe[group_column].isna().any():
        raise ValueError(f"La columna de grupos {group_column} contiene valores nulos.")

    group_frame = dataframe[[group_column, label_column]].drop_duplicates()
    labels_per_group = group_frame.groupby(group_column)[label_column].nunique()
    conflicting = labels_per_group[labels_per_group > 1]
    if not conflicting.empty:
        raise ValueError(
            f"Hay {len(conflicting)} grupos {group_column} con etiquetas contradictorias. "
            "Deben excluirse o resolverse antes de dividir."
        )
    group_frame = group_frame.drop_duplicates(subset=[group_column]).reset_index(drop=True)
    if group_frame[label_column].nunique() < 2:
        raise ValueError("Se requieren al menos dos clases para una división estratificada.")

    temporary_ratio = validation_ratio + test_ratio
    train_groups, temporary_groups = train_test_split(
        group_frame,
        test_size=temporary_ratio,
        random_state=random_state,
        stratify=group_frame[label_column],
    )
    test_share_of_temporary = test_ratio / temporary_ratio
    validation_groups, test_groups = train_test_split(
        temporary_groups,
        test_size=test_share_of_temporary,
        random_state=random_state,
        stratify=temporary_groups[label_column],
    )

    group_assignments: Mapping[str, set] = {
        "train": set(train_groups[group_column]),
        "validation": set(validation_groups[group_column]),
        "test": set(test_groups[group_column]),
    }
    result = {
        split_name: dataframe[dataframe[group_column].isin(group_ids)].copy().reset_index(drop=True)
        for split_name, group_ids in group_assignments.items()
    }

    # Controles explícitos contra fuga de grupos.
    hash_sets = {name: set(part[group_column]) for name, part in result.items()}
    if hash_sets["train"] & hash_sets["validation"]:
        raise RuntimeError("Se detectó fuga de hashes entre train y validation.")
    if hash_sets["train"] & hash_sets["test"]:
        raise RuntimeError("Se detectó fuga de hashes entre train y test.")
    if hash_sets["validation"] & hash_sets["test"]:
        raise RuntimeError("Se detectó fuga de hashes entre validation y test.")
    if sum(len(part) for part in result.values()) != len(dataframe):
        raise RuntimeError("La división perdió o duplicó registros.")
    return result


def split_summary(splits: dict[str, pd.DataFrame], label_column: str = "label") -> dict:
    """Resume tamaños, porcentajes y clases para cada partición."""
    total = sum(len(part) for part in splits.values())
    result = {}
    for name, frame in splits.items():
        result[name] = {
            "records": int(len(frame)),
            "percentage": round(len(frame) / total * 100, 4) if total else 0.0,
            "class_counts": {
                str(key): int(value) for key, value in frame[label_column].value_counts().items()
            },
            "unique_groups": int(frame["image_sha256"].nunique()),
        }
    return result
