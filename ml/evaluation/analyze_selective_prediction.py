
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    ROOT / "ml" / "evaluation" /
    "calibration_predictions.csv"
)

OUTPUT_FILE = (
    ROOT / "ml" / "evaluation" /
    "selective_prediction_results.csv"
)

df = pd.read_csv(INPUT_FILE)

# Evaluate only the two leading sigmoid-calibrated candidates.
selected_models = [
    "Logistic Regression",
    "SVM"
]

df = df[
    (df["model"].isin(selected_models)) &
    (df["calibration"] == "sigmoid")
].copy()

thresholds = [
    0.50, 0.55, 0.60, 0.65,
    0.70, 0.75, 0.80, 0.85, 0.90
]

results = []

for model_name in selected_models:

    model_df = df[df["model"] == model_name]

    y_true = model_df["actual"].to_numpy(dtype=int)

    probabilities = model_df[
        "predicted_probability"
    ].to_numpy(dtype=float)

    confidence = np.maximum(
        probabilities,
        1 - probabilities
    )

    predicted_classes = (
        probabilities >= 0.50
    ).astype(int)

    for threshold in thresholds:

        accepted = confidence >= threshold

        if accepted.sum() == 0:
            continue

        actual = y_true[accepted]
        predicted = predicted_classes[accepted]

        results.append({
            "model": model_name,
            "confidence_threshold": threshold,
            "total_records": len(y_true),
            "accepted_records": int(accepted.sum()),
            "coverage": float(accepted.mean()),
            "abstained_records": int((~accepted).sum()),
            "selective_risk": float(
                1 - accuracy_score(actual, predicted)
            ),
            "accuracy": accuracy_score(actual, predicted),
            "precision": precision_score(
                actual, predicted, zero_division=0
            ),
            "sensitivity": recall_score(
                actual, predicted, zero_division=0
            ),
            "f1": f1_score(
                actual, predicted, zero_division=0
            ),
            "specificity": (
                float(
                    ((actual == 0) & (predicted == 0)).sum()
                    / (actual == 0).sum()
                )
                if (actual == 0).sum() > 0
                else np.nan
            )
        })

results_df = pd.DataFrame(results)

results_df.to_csv(
    OUTPUT_FILE,
    index=False
)

print("\n" + "=" * 85)
print("SELECTIVE PREDICTION RESULTS")
print("=" * 85)

print(
    results_df.round(4).to_string(index=False)
)

print("\nSaved:", OUTPUT_FILE)
print("\nSELECTIVE PREDICTION ANALYSIS COMPLETED")
