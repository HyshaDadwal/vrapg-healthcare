
from datetime import datetime, timezone
import hmac

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.patients.models import Patient
from app.records.models import ClinicalRecord
from app.records.integrity import (
    calculate_record_hash,
    build_integrity_payload
)


records_bp = Blueprint("records", __name__)


def parse_recorded_at(value):
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("recorded_at must be an ISO-8601 string")

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at must include a timezone")

    return parsed.astimezone(timezone.utc)


@records_bp.route("/", methods=["POST"])
@roles_required("researcher", "admin")
def create_record():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON object is required"}), 400

    patient_id = data.get("patient_id")
    record_type = data.get("record_type")
    record_data = data.get("record_data")
    source = data.get("source", "synthetic")
    source_reference = data.get("source_reference")

    if isinstance(patient_id, bool) or not isinstance(patient_id, int):
        return jsonify({"error": "patient_id must be an integer"}), 400

    if not isinstance(record_type, str) or not record_type.strip():
        return jsonify({"error": "record_type is required"}), 400

    if source != "synthetic":
        return jsonify({
            "error": "Only synthetic records are accepted currently"
        }), 400

    if not isinstance(record_data, dict) or not record_data:
        return jsonify({
            "error": "record_data must be a non-empty JSON object"
        }), 400

    if source_reference is not None and not isinstance(source_reference, str):
        return jsonify({"error": "source_reference must be a string"}), 400

    patient = db.session.get(Patient, patient_id)

    if not patient or not patient.is_active:
        return jsonify({"error": "Active patient not found"}), 404

    try:
        recorded_at = parse_recorded_at(data.get("recorded_at"))
    except (ValueError, TypeError):
        return jsonify({
            "error": "recorded_at must be a valid timezone-aware ISO-8601 timestamp"
        }), 400

    user_id = int(get_jwt_identity())

    integrity_payload = build_integrity_payload(
        patient_id=patient.id,
        record_type=record_type.strip(),
        source=source,
        source_reference=source_reference,
        recorded_at=recorded_at.isoformat() if recorded_at else None,
        record_data=record_data,
        created_by_user_id=user_id
    )

    record_hash = calculate_record_hash(integrity_payload)

    record = ClinicalRecord(
        patient_id=patient.id,
        record_type=record_type.strip(),
        source=source,
        source_reference=source_reference,
        recorded_at=recorded_at,
        record_data=record_data,
        record_hash=record_hash,
        created_by_user_id=user_id
    )

    try:
        db.session.add(record)
        db.session.commit()

        return jsonify({
            "message": "Clinical record registered successfully",
            "record": record.to_dict()
        }), 201

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to register clinical record"}), 500


@records_bp.route("/<int:record_id>", methods=["GET"])
@roles_required("researcher", "admin")
def get_record(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    return jsonify({"record": record.to_dict()}), 200


@records_bp.route("/<int:record_id>/verify", methods=["GET"])
@roles_required("researcher", "admin")
def verify_record(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    integrity_payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=(
            record.recorded_at.astimezone(timezone.utc).isoformat()
            if record.recorded_at else None
        ),
        record_data=record.record_data,
        created_by_user_id=record.created_by_user_id
    )

    calculated_hash = calculate_record_hash(integrity_payload)

    is_valid = hmac.compare_digest(
        record.record_hash,
        calculated_hash
    )

    return jsonify({
        "record_id": record.id,
        "integrity_status": "valid" if is_valid else "tampered",
        "integrity_result": "PASS" if is_valid else "FAIL",
        "stored_hash": record.record_hash,
        "calculated_hash": calculated_hash
    }), 200
