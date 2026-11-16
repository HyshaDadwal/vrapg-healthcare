from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "ca_rfx_v2.joblib"

artifact = joblib.load(MODEL_PATH)

# Compatibility fix for older saved SimpleImputer pipelines
for key in ("rf_model", "xgb_model"):
    pipeline = artifact.get(key)
    if pipeline is not None and "imputer" in pipeline.named_steps:
        imputer = pipeline.named_steps["imputer"]
        if not hasattr(imputer, "_fill_dtype") and hasattr(imputer, "_fit_dtype"):
            imputer._fill_dtype = imputer._fit_dtype

FEATURES = artifact["feature_names"]
THRESHOLD = float(artifact["threshold"])

app = Flask(__name__)


def predict_probability(values):
    sample = pd.DataFrame(
        [[values[name] for name in FEATURES]],
        columns=FEATURES,
        dtype=float,
    )

    rf_raw = artifact["rf_model"].predict_proba(sample)[:, 1]
    xgb_raw = artifact["xgb_model"].predict_proba(sample)[:, 1]

    rf_cal = artifact["rf_calibrator"].predict_proba(
        rf_raw.reshape(-1, 1)
    )[:, 1]

    xgb_cal = artifact["xgb_calibrator"].predict_proba(
        xgb_raw.reshape(-1, 1)
    )[:, 1]

    rf_conf = np.maximum(rf_cal, 1 - rf_cal)
    xgb_conf = np.maximum(xgb_cal, 1 - xgb_cal)

    rf_score = float(artifact["rf_reliability"]) * rf_conf
    xgb_score = float(artifact["xgb_reliability"]) * xgb_conf

    total = rf_score + xgb_score
    if np.any(total <= 0):
        raise ValueError("Unable to calculate ensemble weights.")

    rf_weight = rf_score / total
    xgb_weight = xgb_score / total

    probability = float(
        (rf_weight * rf_cal + xgb_weight * xgb_cal)[0]
    )
    return probability


@app.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "model": artifact["model_name"],
        "features": FEATURES,
    })


@app.post("/predict")
def predict():
    body = request.get_json(silent=True)

    if not isinstance(body, dict):
        return jsonify({"error": "Expected a JSON object."}), 400

    missing = [name for name in FEATURES if name not in body]
    if missing:
        return jsonify({
            "error": "Missing required features.",
            "missing": missing,
        }), 400

    values = {}
    try:
        for name in FEATURES:
            value = body[name]
            if isinstance(value, bool):
                raise ValueError(f"{name} must be numeric.")
            number = float(value)
            if not np.isfinite(number):
                raise ValueError(f"{name} must be finite.")
            values[name] = number

        probability = predict_probability(values)

    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify({"error": "Prediction could not be completed."}), 500

    return jsonify({
        "model": artifact["model_name"],
        "estimated_probability": round(probability, 6),
        "threshold": THRESHOLD,
        "model_class": int(probability >= THRESHOLD),
        "disclaimer": (
            "Experimental research output; not a clinical diagnosis "
            "or a substitute for professional medical assessment."
        ),
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
