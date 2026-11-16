
from pathlib import Path

import joblib
import pandas as pd

from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    log_loss
)

ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = ROOT / "ml" / "data" / "splits"
ARTIFACT_DIR = ROOT / "ml" / "artifacts"
OUTPUT_DIR = ROOT / "ml" / "evaluation"

X_train = pd.read_csv(SPLIT_DIR / "X_train.csv")
y_train = pd.read_csv(SPLIT_DIR / "y_train.csv").squeeze()

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

model_files = {
    "SVM": ARTIFACT_DIR / "tuned_svm.joblib",
    "Logistic Regression": ARTIFACT_DIR / "tuned_logistic_regression.joblib",
    "Random Forest": ARTIFACT_DIR / "tuned_random_forest.joblib"
}

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

results = []
prediction_frames = []

for model_name, model_path in model_files.items():

    print("\n" + "=" * 65)
    print(f"CALIBRATION: {model_name}")
    print("=" * 65)

    base_model = joblib.load(model_path)

    # Avoid deprecated internal SVC probability estimation.
    if model_name == "SVM":
        base_model.set_params(model__probability=False)

    for method in ["sigmoid", "isotonic"]:

        print(f"\nTesting calibration method: {method}")

        calibrated = CalibratedClassifierCV(
            estimator=clone(base_model),
            method=method,
            cv=3,
            ensemble=False
        )

        probabilities = cross_val_predict(
            calibrated,
            X_train,
            y_train,
            cv=outer_cv,
            method="predict_proba",
            n_jobs=1
        )[:, 1]

        metrics = {
            "model": model_name,
            "calibration": method,
            "roc_auc": roc_auc_score(y_train, probabilities),
            "pr_auc": average_precision_score(y_train, probabilities),
            "brier_score": brier_score_loss(y_train, probabilities),
            "log_loss": log_loss(y_train, probabilities)
        }

        results.append(metrics)

        print("ROC-AUC:", round(metrics["roc_auc"], 4))
        print("PR-AUC:", round(metrics["pr_auc"], 4))
        print("Brier score:", round(metrics["brier_score"], 4))
        print("Log loss:", round(metrics["log_loss"], 4))

        prediction_frames.append(
            pd.DataFrame({
                "model": model_name,
                "calibration": method,
                "actual": y_train,
                "predicted_probability": probabilities
            })
        )

        # Fit the final calibrated candidate using training data only.
        final_model = CalibratedClassifierCV(
            estimator=clone(base_model),
            method=method,
            cv=5,
            ensemble=False
        )

        final_model.fit(X_train, y_train)

        output_path = (
            ARTIFACT_DIR /
            f"calibrated_{model_name.lower().replace(' ', '_')}_{method}.joblib"
        )

        joblib.dump(final_model, output_path)

        print("Saved:", output_path)

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by="brier_score",
    ascending=True
)

results_df.to_csv(
    OUTPUT_DIR / "calibration_results.csv",
    index=False
)

predictions_df = pd.concat(
    prediction_frames,
    ignore_index=True
)

predictions_df.to_csv(
    OUTPUT_DIR / "calibration_predictions.csv",
    index=False
)

print("\n" + "=" * 65)
print("CALIBRATION COMPARISON")
print("=" * 65)

print(results_df.to_string(index=False))

print("\nSaved:")
print(OUTPUT_DIR / "calibration_results.csv")
print(OUTPUT_DIR / "calibration_predictions.csv")

print("\nCALIBRATION COMPLETED")
