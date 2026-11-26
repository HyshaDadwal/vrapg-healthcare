
from flask import Blueprint, jsonify, current_app, request
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.auth.models import User
from app.admission.service import evaluate_record_admission
from app.records.models import ClinicalRecord
from app.records.encryption import decrypt_record_data
from app.predictions.models import PredictionAudit
from app.predictions.service import predict_record_data
from app.patients.models import Patient

predictions_bp = Blueprint("predictions", __name__)


def _safe_admission_checks(admission_result):
    """
    Store check names and statuses only.
    Never copy clinical values or record hashes into the audit log.
    """

    raw_checks = admission_result.get(
        "checks",
        admission_result.get("admission_checks", {})
    )

    safe_checks = {}

    if isinstance(raw_checks, dict):
        for name, details in raw_checks.items():
            if isinstance(details, dict):
                safe_checks[str(name)] = {
                    "status": details.get("status")
                }
            elif isinstance(details, str):
                safe_checks[str(name)] = {
                    "status": details
                }

    elif isinstance(raw_checks, list):
        for index, details in enumerate(raw_checks):
            if isinstance(details, dict):
                name = details.get("name", f"check_{index}")
                safe_checks[str(name)] = {
                    "status": details.get("status")
                }

    return safe_checks


def _save_prediction_audit(
    requester_id,
    record_id,
    patient_id,
    http_status,
    admission_result,
    prediction_result=None,
    prediction_executed=False,
    failure_reason=None
):
    """Persist a privacy-conscious prediction request audit."""

    admission_result = admission_result or {}
    prediction_result = prediction_result or {}

    audit = PredictionAudit(
        requester_user_id=requester_id,
        requested_record_id=record_id,
        patient_id=patient_id,
        http_status=http_status,
        governance_result=admission_result.get("governance_result"),
        clinical_result=admission_result.get("clinical_result"),
        admission_decision=admission_result.get("admission_decision"),
        admission_checks=_safe_admission_checks(admission_result),
        prediction_executed=prediction_executed,
        model_name=prediction_result.get("model"),
        estimated_probability=prediction_result.get(
            "estimated_probability"
        ),
        confidence=prediction_result.get("confidence"),
        prediction_decision=prediction_result.get(
            "prediction_decision"
        ),
        predicted_class=prediction_result.get("predicted_class"),
        failure_reason=failure_reason
    )

    db.session.add(audit)
    db.session.commit()


@predictions_bp.post("/records/<int:record_id>")
@roles_required("researcher", "admin")
def predict_clinical_record(record_id):

    requester_id = int(get_jwt_identity())

    # Retrieve the record independently so its patient ID can
    # be included in the audit, even when admission is rejected.
    record = db.session.get(ClinicalRecord, record_id)
    patient_id = record.patient_id if record else None

    admission_result, status_code = evaluate_record_admission(
        record_id=record_id,
        requester_id=requester_id
    )

    prediction_result = None
    prediction_executed = False
    failure_reason = None

    if status_code != 200:
        response_payload = admission_result
        response_status = status_code
        failure_reason = "Admission evaluation did not complete successfully."

    else:
        admission_decision = admission_result.get(
            "admission_decision"
        )

        # REVIEW and REJECT must never reach the prediction model.
        if admission_decision != "ADMIT":
            response_payload = {
                "record_id": record_id,
                "admission_decision": admission_decision,
                "prediction_executed": False,
                "prediction_decision": None,
                "admission": admission_result
            }
            response_status = 200

        elif record is None:
            response_payload = {
                "error": "Clinical record not found."
            }
            response_status = 404
            failure_reason = "Clinical record not found."

        else:
            try:
                record_data = decrypt_record_data(
                    envelope=record.record_data,
                    record_id=record.id,
                    patient_id=record.patient_id,
                    record_type=record.record_type,
                )

                prediction_result = predict_record_data(record_data)

                prediction_executed = True

                response_payload = {
                    "record_id": record.id,
                    "patient_id": record.patient_id,
                    "admission_decision": admission_decision,
                    "prediction_executed": True,
                    "admission": admission_result,
                    "prediction": prediction_result
                }
                response_status = 200

            except FileNotFoundError:
                current_app.logger.exception(
                    "Prediction model artifact is unavailable."
                )

                response_payload = {
                    "error": "Prediction service is unavailable."
                }
                response_status = 503
                failure_reason = "Prediction model artifact unavailable."

            except Exception:
                current_app.logger.exception(
                    "Prediction execution failed."
                )

                response_payload = {
                    "error": "Prediction could not be completed."
                }
                response_status = 500
                failure_reason = "Prediction execution failed."

    # Persist the outcome before returning the response.
    try:
        _save_prediction_audit(
            requester_id=requester_id,
            record_id=record_id,
            patient_id=patient_id,
            http_status=response_status,
            admission_result=admission_result,
            prediction_result=prediction_result,
            prediction_executed=prediction_executed,
            failure_reason=failure_reason
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Could not persist prediction audit."
        )

        # Do not return a successful prediction response when
        # its required audit entry could not be saved.
        return jsonify({
            "error": "Prediction request could not be audited."
        }), 500

    return jsonify(response_payload), response_status


@predictions_bp.get("/audits")
@roles_required("researcher", "admin")
def get_prediction_audits():

    requester_id = int(get_jwt_identity())
    requester = db.session.get(User, requester_id)

    if requester is None:
        return jsonify({"error": "User not found."}), 404

    limit = request.args.get("limit", default=50, type=int)
    limit = max(1, min(limit or 50, 100))

    query = PredictionAudit.query

    # Researchers can see only their own audit entries.
    # Administrators can see all entries.
    if requester.role != "admin":
        query = query.filter_by(
            requester_user_id=requester_id
        )

    audits = (
        query
        .order_by(PredictionAudit.requested_at.desc())
        .limit(limit)
        .all()
    )

    return jsonify({
        "count": len(audits),
        "audits": [audit.to_dict() for audit in audits]
    }), 200

@predictions_bp.get("/my-history")
@roles_required("patient")
def get_my_prediction_history():

    requester_id = int(get_jwt_identity())

    patient = Patient.query.filter_by(
        user_id=requester_id,
        is_active=True
    ).first()

    if patient is None:
        return jsonify({"error": "Active patient profile not found."}), 404

    limit = request.args.get("limit", default=50, type=int)
    limit = max(1, min(limit or 50, 100))

    audits = (
        PredictionAudit.query
        .join(
            ClinicalRecord,
            PredictionAudit.requested_record_id == ClinicalRecord.id
        )
        .filter(
            PredictionAudit.patient_id == patient.id,
            ClinicalRecord.patient_id == patient.id,
            PredictionAudit.prediction_executed.is_(True)
        )
        .order_by(PredictionAudit.requested_at.desc())
        .limit(limit)
        .all()
    )

    history = [
        {
            "id": audit.id,
            "requested_at": audit.requested_at.isoformat(),
            "model_name": audit.model_name,
            "estimated_probability": audit.estimated_probability,
            "confidence": audit.confidence,
            "prediction_decision": audit.prediction_decision,
            "predicted_class": audit.predicted_class,
        }
        for audit in audits
    ]

    return jsonify({
        "count": len(history),
        "history": history
    }), 200
