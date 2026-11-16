
import re

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.patients.models import Patient


patients_bp = Blueprint("patients", __name__)


@patients_bp.post("/")
@roles_required("researcher", "admin")
def create_patient():

    data = request.get_json(silent=True) or {}

    patient_code = data.get("patient_code", "").strip().upper()
    source = data.get("source", "synthetic").strip().lower()

    if not re.fullmatch(r"[A-Z0-9_-]{3,64}", patient_code):
        return jsonify({
            "error": "Invalid patient code"
        }), 400

    if source not in ("synthetic", "clinical"):
        return jsonify({
            "error": "Invalid patient source"
        }), 400

    # Researchers may create synthetic research records only.
    if source == "clinical":
        return jsonify({
            "error": "Clinical patient registration requires an authorized clinical workflow"
        }), 403

    existing = Patient.query.filter_by(
        patient_code=patient_code
    ).first()

    if existing:
        return jsonify({
            "error": "Patient code already exists"
        }), 409

    patient = Patient(
        patient_code=patient_code,
        source=source,
        created_by_user_id=int(get_jwt_identity())
    )

    db.session.add(patient)
    db.session.commit()

    return jsonify({
        "message": "Patient registered successfully",
        "patient": patient.to_dict()
    }), 201


@patients_bp.get("/")
@roles_required("researcher", "admin")
def get_patients():

    patients = Patient.query.order_by(
        Patient.created_at.desc()
    ).all()

    return jsonify({
        "count": len(patients),
        "patients": [patient.to_dict() for patient in patients]
    }), 200


@patients_bp.get("/<int:patient_id>")
@roles_required("researcher", "admin")
def get_patient(patient_id):

    patient = db.session.get(Patient, patient_id)

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    return jsonify({
        "patient": patient.to_dict()
    }), 200
