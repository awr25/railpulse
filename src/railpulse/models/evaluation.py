from __future__ import annotations

from typing import Any

import pandas as pd
import numpy as np

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    brier_score_loss,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.base import BaseEstimator

def build_model_pipeline(
    numeric_features: list[str],
    categorical_features: list[str] | None,
    estimator: BaseEstimator,
) -> Pipeline:
    """
    Build a modelling pipeline with shared preprocessing.
    """

    categorical_features = categorical_features or []

    transformers: list[tuple[str, Any, list[str]]] = []

    if numeric_features:
        numeric_transformer = Pipeline(
            steps=[
                (
                    "imputer",
                    SimpleImputer(strategy="median"),
                ),
            ]
        )

        transformers.append(
            (
                "numeric",
                numeric_transformer,
                numeric_features,
            )
        )

    if categorical_features:
        categorical_transformer = Pipeline(
            steps=[
                (
                    "onehot",
                    OneHotEncoder(
                        handle_unknown="ignore",
                        sparse_output=False,
                    ),
                ),
            ]
        )

        transformers.append(
            (
                "categorical",
                categorical_transformer,
                categorical_features,
            )
        )

    preprocessor = ColumnTransformer(
        transformers=transformers
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", estimator),
        ]
    )

def evaluate_feature_set(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    numeric_features: list[str],
    estimator: BaseEstimator,
    categorical_features: list[str] | None = None,
    target: str = "target_late",
) -> dict[str, Any]:
    """
    Fit a model and evaluate its validation probabilities.
    """

    categorical_features = categorical_features or []

    features = (
        numeric_features
        + categorical_features
    )

    model = build_model_pipeline(
        numeric_features=numeric_features,
        categorical_features=categorical_features,
        estimator=estimator,
    )

    model.fit(
        train[features],
        train[target],
    )

    probability = model.predict_proba(
        validation[features]
    )[:, 1]

    return {
        "model": model,
        "roc_auc": roc_auc_score(
            validation[target],
            probability,
        ),
        "brier_score": brier_score_loss(
            validation[target],
            probability,
        ),
    }


def compare_feature_sets(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    feature_sets: dict[str, dict[str, list[str]]],
    estimator: BaseEstimator,
    target: str = "target_late",
) -> pd.DataFrame:
    """
    Compare models using different feature sets.
    """

    rows = []

    for name, feature_set in feature_sets.items():

        result = evaluate_feature_set(
            train=train,
            validation=validation,
            numeric_features=feature_set.get(
                "numeric",
                [],
            ),
            categorical_features=feature_set.get(
                "categorical",
                [],
            ),
            estimator=estimator,
            target=target,
        )

        rows.append(
            {
                "model": name,
                "roc_auc": result["roc_auc"],
                "brier_score": result["brier_score"],
            }
        )

    return pd.DataFrame(rows)

def bootstrap_metrics_by_service(
    y_true: pd.Series,
    y_probability: np.ndarray,
    service_ids: pd.Series,
    n_bootstrap: int = 1000,
    random_state: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(random_state)

    data = pd.DataFrame({
        "target": y_true.to_numpy(),
        "probability": y_probability,
        "service_id": service_ids.to_numpy(),
    })

    service_ids_unique = data["service_id"].unique()
    n_services = len(service_ids_unique)

    results = []

    for _ in range(n_bootstrap):
        sampled_services = rng.choice(
            service_ids_unique,
            size=n_services,
            replace=True,
        )

        # A service may be selected multiple times in a bootstrap
        # sample, so concatenate each selected service separately.
        bootstrap_sample = pd.concat(
            [
                data[data["service_id"] == service_id]
                for service_id in sampled_services
            ],
            ignore_index=True,
        )

        # AUC requires both target classes.
        if bootstrap_sample["target"].nunique() < 2:
            continue

        results.append({
            "roc_auc": roc_auc_score(
                bootstrap_sample["target"],
                bootstrap_sample["probability"],
            ),
            "brier_score": brier_score_loss(
                bootstrap_sample["target"],
                bootstrap_sample["probability"],
            ),
        })

    return pd.DataFrame(results)