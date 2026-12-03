from pathlib import Path
import csv
import joblib
import pandas as pd
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    log_loss,
)

ROOT = Path(__file__).resolve().parents[2]
SPLIT_DIR = ROOT / "ml/data/splits"
ARTIFACT_DIR = ROOT / "ml/artifacts"
OUTPUT = ROOT / "ml/evaluation/calibration_test_comparison.csv"

X_test = pd.read_csv(SPLIT_DIR / "X_test.csv")
y_test = pd.read_csv(SPLIT_DIR / "y_test.csv").squeeze()

models = {
    "Uncalibrated Logistic Regression":
        ARTIFACT_DIR / "tuned_logistic_regression.joblib",
    "Sigmoid-Calibrated Logistic Regression":
        ARTIFACT_DIR / "calibrated_logistic_regression_sigmoid.joblib",
}

results = []

for name, model_path in models.items():
    model = joblib.load(model_path)
    probabilities = model.predict_proba(X_test)[:, 1]

    results.append({
        "model": name,
        "test_records": len(y_test),
        "roc_auc": roc_auc_score(y_test, probabilities),
        "pr_auc": average_precision_score(y_test, probabilities),
        "brier_score": brier_score_loss(y_test, probabilities),
        "log_loss": log_loss(y_test, probabilities, labels=[0, 1]),
    })

with OUTPUT.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=results[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)

for result in results:
    print(f"\n{result['model']}")
    for metric, value in result.items():
        if metric != "model":
            print(f"{metric}: {value}")

print(f"\nSaved comparison to: {OUTPUT.relative_to(ROOT)}")
