
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[3]

MODEL_PATH = (
    ROOT_DIR
    / "ml"
    / "artifacts"
    / "calibrated_logistic_regression_sigmoid.joblib"
)

MODEL_NAME = "Logistic Regression + Sigmoid"

FEATURES = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
]

CLASSIFICATION_THRESHOLD = 0.50
CONFIDENCE_THRESHOLD = 0.80


@lru_cache(maxsize=1)
def load_prediction_model():
    """Load the calibrated model once and reuse it."""

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Prediction model not found: {MODEL_PATH}"
        )

    return joblib.load(MODEL_PATH)


def predict_record_data(record_data):
    """Generate a prediction for an admitted clinical record."""

    if not isinstance(record_data, dict):
        raise ValueError("Record data must be a JSON object.")

    missing = [
        feature for feature in FEATURES
        if feature not in record_data
    ]

    unexpected = [
        feature for feature in record_data
        if feature not in FEATURES
    ]

    if missing or unexpected:
        raise ValueError(
            "Record features do not match the model's expected inputs."
        )

    values = {}

    for feature in FEATURES:
        value = record_data[feature]

        if isinstance(value, bool):
            raise ValueError(f"{feature} must be numeric.")

        try:
            values[feature] = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{feature} must be numeric.")

    input_frame = pd.DataFrame(
        [values],
        columns=FEATURES
    )

    model = load_prediction_model()

    probability = float(
        model.predict_proba(input_frame)[0][1]
    )

    if not 0 <= probability <= 1:
        raise ValueError("Model returned an invalid probability.")

    confidence = max(probability, 1 - probability)

    candidate_class = int(
        probability >= CLASSIFICATION_THRESHOLD
    )

    prediction_decision = (
        "PREDICT"
        if confidence >= CONFIDENCE_THRESHOLD
        else "ABSTAIN"
    )

    # Do not issue a class prediction when the model abstains.
    predicted_class = (
        candidate_class
        if prediction_decision == "PREDICT"
        else None
    )

    predicted_label = None

    if predicted_class is not None:
        predicted_label = (
            "positive"
            if predicted_class == 1
            else "negative"
        )

    return {
        "model": MODEL_NAME,
        "estimated_probability": round(probability, 6),
        "confidence": round(confidence, 6),
        "classification_threshold": CLASSIFICATION_THRESHOLD,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "prediction_decision": prediction_decision,
        "predicted_class": predicted_class,
        "predicted_label": predicted_label,
        "disclaimer": (
            "Research prototype using the PIMA benchmark dataset. "
            "This output is not a clinical diagnosis."
        )
    }
