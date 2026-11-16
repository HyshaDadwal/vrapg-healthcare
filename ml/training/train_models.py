
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier

from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
)


ROOT = Path(__file__).resolve().parents[2]
SPLIT_DIR = ROOT / "ml/data/splits"
ARTIFACT_DIR = ROOT / "ml/artifacts/candidates"
EVALUATION_DIR = ROOT / "ml/evaluation"

RANDOM_STATE = 42
N_SPLITS = 5


def build_models():
    return {
        "Logistic Regression": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(
                max_iter=3000,
                random_state=RANDOM_STATE
            )),
        ]),

        "Random Forest": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", RandomForestClassifier(
                n_estimators=400,
                max_depth=None,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=RANDOM_STATE,
                n_jobs=-1
            )),
        ]),

        "SVM": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", SVC(
                C=1.0,
                kernel="rbf",
                probability=True,
                random_state=RANDOM_STATE
            )),
        ]),

        "XGBoost": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", XGBClassifier(
                n_estimators=300,
                max_depth=3,
                learning_rate=0.03,
                subsample=0.85,
                colsample_bytree=0.85,
                objective="binary:logistic",
                eval_metric="logloss",
                random_state=RANDOM_STATE,
                n_jobs=1
            )),
        ]),
    }


def calculate_metrics(y_true, probabilities):
    predictions = (probabilities >= 0.5).astype(int)

    return {
        "accuracy": accuracy_score(y_true, predictions),
        "balanced_accuracy": balanced_accuracy_score(
            y_true, predictions
        ),
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "roc_auc": roc_auc_score(y_true, probabilities),
        "pr_auc": average_precision_score(y_true, probabilities),
        "brier_score": brier_score_loss(y_true, probabilities),
    }


def main():
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

    X_train = pd.read_csv(SPLIT_DIR / "X_train.csv")
    y_train = pd.read_csv(SPLIT_DIR / "y_train.csv")["Outcome"]

    if len(X_train) != len(y_train):
        raise ValueError("Training features and labels have different lengths.")

    cv = StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE
    )

    models = build_models()

    results = []
    prediction_frames = []

    for name, pipeline in models.items():
        print("\n" + "=" * 55)
        print("TRAINING:", name)
        print("=" * 55)

        # Generate out-of-fold probabilities.
        # Every record is predicted by a model that did not train on it.
        probabilities = cross_val_predict(
            clone(pipeline),
            X_train,
            y_train,
            cv=cv,
            method="predict_proba",
            n_jobs=1
        )[:, 1]

        metrics = calculate_metrics(y_train, probabilities)
        metrics["model"] = name
        results.append(metrics)

        prediction_frames.append(pd.DataFrame({
            "model": name,
            "actual": y_train.to_numpy(),
            "probability": probabilities,
        }))

        print("Cross-validation results:")
        for metric, value in metrics.items():
            if metric != "model":
                print(f"{metric}: {value:.4f}")

        # Fit a final candidate using the complete training partition.
        # The independent test partition remains untouched.
        fitted_model = clone(pipeline)
        fitted_model.fit(X_train, y_train)

        filename = name.lower().replace(" ", "_") + ".joblib"
        joblib.dump(fitted_model, ARTIFACT_DIR / filename)

        print("Saved candidate:", filename)

    results_df = pd.DataFrame(results)
    results_df = results_df.sort_values(
        by="roc_auc",
        ascending=False
    )

    results_df.to_csv(
        EVALUATION_DIR / "cross_validation_results.csv",
        index=False
    )

    predictions_df = pd.concat(
        prediction_frames,
        ignore_index=True
    )

    predictions_df.to_csv(
        EVALUATION_DIR / "cross_validation_predictions.csv",
        index=False
    )

    print("\n" + "=" * 65)
    print("FINAL CROSS-VALIDATION COMPARISON")
    print("=" * 65)
    print(results_df.to_string(index=False))

    print("\nSaved evaluation files:")
    print(EVALUATION_DIR / "cross_validation_results.csv")
    print(EVALUATION_DIR / "cross_validation_predictions.csv")

    print("\nMODEL TRAINING COMPLETED")


if __name__ == "__main__":
    main()
