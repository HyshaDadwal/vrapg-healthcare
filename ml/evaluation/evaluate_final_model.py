
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    log_loss,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = ROOT / "ml" / "data" / "splits"
ARTIFACT_DIR = ROOT / "ml" / "artifacts"
OUTPUT_DIR = ROOT / "ml" / "evaluation"

MODEL_PATH = (
    ARTIFACT_DIR /
    "calibrated_logistic_regression_sigmoid.joblib"
)

CLASSIFICATION_THRESHOLD = 0.50
CONFIDENCE_THRESHOLD = 0.80

# Load the selected model and untouched test data.
model = joblib.load(MODEL_PATH)

X_test = pd.read_csv(SPLIT_DIR / "X_test.csv")
y_test = pd.read_csv(SPLIT_DIR / "y_test.csv").squeeze()

# Obtain calibrated probabilities.
probabilities = model.predict_proba(X_test)[:, 1]

# Binary class prediction.
predictions = (
    probabilities >= CLASSIFICATION_THRESHOLD
).astype(int)

# Confidence in the predicted class.
confidence = np.maximum(
    probabilities,
    1 - probabilities
)

# Selective prediction decision.
accepted = confidence >= CONFIDENCE_THRESHOLD

# Overall probability metrics use every test record.
overall_metrics = {
    "test_records": len(y_test),
    "roc_auc": roc_auc_score(y_test, probabilities),
    "pr_auc": average_precision_score(y_test, probabilities),
    "brier_score": brier_score_loss(y_test, probabilities),
    "log_loss": log_loss(y_test, probabilities)
}

# Selective metrics use accepted records only.
y_accepted = y_test.to_numpy()[accepted]
pred_accepted = predictions[accepted]

accepted_count = int(accepted.sum())
abstained_count = int((~accepted).sum())

selective_metrics = {
    "confidence_threshold": CONFIDENCE_THRESHOLD,
    "accepted_records": accepted_count,
    "abstained_records": abstained_count,
    "coverage": float(accepted.mean()),
}

if accepted_count > 0:
    tn, fp, fn, tp = confusion_matrix(
        y_accepted,
        pred_accepted,
        labels=[0, 1]
    ).ravel()

    selective_metrics.update({
        "selective_risk": float(
            1 - accuracy_score(y_accepted, pred_accepted)
        ),
        "selective_accuracy": accuracy_score(
            y_accepted, pred_accepted
        ),
        "precision": precision_score(
            y_accepted, pred_accepted, zero_division=0
        ),
        "sensitivity": recall_score(
            y_accepted, pred_accepted, zero_division=0
        ),
        "specificity": (
            tn / (tn + fp) if (tn + fp) else np.nan
        ),
        "f1": f1_score(
            y_accepted, pred_accepted, zero_division=0
        ),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp)
    })

else:
    selective_metrics["selective_risk"] = np.nan

# Save one row per test record.
prediction_output = X_test.copy()

prediction_output["actual"] = y_test.to_numpy()
prediction_output["predicted_probability"] = probabilities
prediction_output["predicted_class"] = predictions
prediction_output["confidence"] = confidence
prediction_output["decision"] = np.where(
    accepted, "PREDICT", "ABSTAIN"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

prediction_output.to_csv(
    OUTPUT_DIR / "final_test_predictions.csv",
    index=False
)

summary = pd.DataFrame([
    {"section": "overall", **overall_metrics},
    {"section": "selective", **selective_metrics}
])

summary.to_csv(
    OUTPUT_DIR / "final_test_metrics.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL INDEPENDENT TEST EVALUATION")
print("=" * 65)

print("\nOVERALL PROBABILITY METRICS")
for key, value in overall_metrics.items():
    print(f"{key}: {value:.4f}" if isinstance(value, float)
          else f"{key}: {value}")

print("\nSELECTIVE PREDICTION METRICS")
for key, value in selective_metrics.items():
    if isinstance(value, (float, np.floating)):
        print(f"{key}: {value:.4f}")
    else:
        print(f"{key}: {value}")

print("\nSaved:")
print(OUTPUT_DIR / "final_test_predictions.csv")
print(OUTPUT_DIR / "final_test_metrics.csv")

print("\nFINAL EVALUATION COMPLETED")
