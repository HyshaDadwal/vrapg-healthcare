
from flask import Blueprint, jsonify, current_app
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.admission.service import evaluate_record_admission
from app.records.models import ClinicalRecord
from app.predictions.service import predict_record_data


predictions_bp = Blueprint("predictions", __name__)


@predictions_bp.post("/records/<int:record_id>")
@roles_required("researcher", "admin")
def predict_clinical_record(record_id):

    requester_id = int(get_jwt_identity())

    # Step 1: Run the existing VRAPG admission gate.
    admission_result, status_code = evaluate_record_admission(
        record_id=record_id,
        requester_id=requester_id
    )

    if status_code != 200:
        return jsonify(admission_result), status_code

    admission_decision = admission_result["admission_decision"]

    # Step 2: Never execute prediction for REVIEW or REJECT.
    if admission_decision != "ADMIT":
        return jsonify({
            "record_id": record_id,
            "admission_decision": admission_decision,
            "prediction_executed": False,
            "prediction_decision": None,
            "admission": admission_result
        }), 200

    # Step 3: Retrieve the admitted record.
    record = db.session.get(ClinicalRecord, record_id)

    if record is None:
        return jsonify({
            "error": "Clinical record not found."
        }), 404

    # Step 4: Execute the calibrated prediction model.
    try:
        prediction_result = predict_record_data(
            record.record_data
        )

    except FileNotFoundError:
        current_app.logger.exception(
            "Prediction model artifact is unavailable."
        )
        return jsonify({
            "error": "Prediction service is unavailable."
        }), 503

    except Exception:
        current_app.logger.exception(
            "Prediction execution failed."
        )
        return jsonify({
            "error": "Prediction could not be completed."
        }), 500

    # Step 5: Return admission and prediction decisions.
    return jsonify({
        "record_id": record.id,
        "patient_id": record.patient_id,
        "admission_decision": admission_decision,
        "prediction_executed": True,
        "admission": admission_result,
        "prediction": prediction_result
    }), 200
