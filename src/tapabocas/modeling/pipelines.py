"""Pipelines comparables con estrategias diferentes de selección de características."""

from __future__ import annotations

from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.feature_selection import SelectFromModel, SelectKBest, f_classif
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


def build_svc_pipeline(top_k: int = 256, seed: int = 42) -> Pipeline:
    """SVC RBF con filtro univariante ANOVA y estandarización."""
    if top_k < 1:
        raise ValueError("top_k debe ser un entero positivo.")
    return Pipeline(
        steps=[
            ("selection", SelectKBest(score_func=f_classif, k=top_k)),
            ("scaler", StandardScaler()),
            (
                "classifier",
                SVC(C=10.0, kernel="rbf", class_weight="balanced", random_state=seed),
            ),
        ]
    )


def build_random_forest_pipeline(top_k: int = 256, seed: int = 42) -> Pipeline:
    """Random Forest precedido por selección embebida con ExtraTrees."""
    if top_k < 1:
        raise ValueError("top_k debe ser un entero positivo.")
    selector = SelectFromModel(
        estimator=ExtraTreesClassifier(
            n_estimators=150,
            max_features="sqrt",
            class_weight="balanced",
            n_jobs=-1,
            random_state=seed,
        ),
        threshold=-float("inf"),
        max_features=top_k,
    )
    classifier = RandomForestClassifier(
        n_estimators=350,
        max_features="sqrt",
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        n_jobs=-1,
        random_state=seed,
    )
    return Pipeline(steps=[("selection", selector), ("classifier", classifier)])
