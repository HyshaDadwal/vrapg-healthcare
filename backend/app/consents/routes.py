
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.auth.models import User
from app.patients.models import Patient
from app.consents.models import Consent


consents_bp = Blueprint("consents", __name__)

ALLOWED_PURPOSES = {
    "diabetes_prediction"
}


# PATIENT: Grant consent to a specific researcher.
@consents_bp.post("/")
@roles_required("patient")
def grant_consent():

    data = request.get_json(silent=True) or {}

    researcher_email = data.get("researcher_email", "").strip().lower()
    purpose = data.get("purpose", "").strip().lower()
    expires_at_text = data.get("expires_at", "").strip()

    if not researcher_email or not purpose or not expires_at_text:
        return jsonify({
            "error": "Researcher email, purpose and expiry are required"
        }), 400

    if purpose not in ALLOWED_PURPOSES:
        return jsonify({
            "error": "Unsupported consent purpose"
        }), 400

    # Require an ISO-8601 expiry timestamp with a timezone.
    try:
        expires_at = datetime.fromisoformat(
            expires_at_text.replace("Z", "+00:00")
        )

        if expires_at.tzinfo is None or expires_at.utcoffset() is None:
            raise ValueError("Timezone is required")

        expires_at = expires_at.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid expiry. Use ISO-8601 with a timezone."
        }), 400

    now = datetime.now(timezone.utc)

    if expires_at <= now:
        return jsonify({
            "error": "Consent expiry must be in the future"
        }), 400

    patient_user_id = int(get_jwt_identity())

    patient = Patient.query.filter_by(
        user_id=patient_user_id,
        is_active=True
    ).first()

    if not patient:
        return jsonify({
            "error": "No active patient record is linked to this account"
        }), 404

    researcher = User.query.filter_by(
        email=researcher_email,
        role="researcher",
        is_active=True
    ).first()

    if not researcher:
        return jsonify({
            "error": "Active researcher account not found"
        }), 404

    # Prevent duplicate currently valid consent for the same scope.
    existing = Consent.query.filter_by(
        patient_id=patient.id,
        grantee_user_id=researcher.id,
        purpose=purpose,
        status="active"
    ).order_by(Consent.granted_at.desc()).first()

    if existing and existing.expires_at > now:
        return jsonify({
            "error": "An active consent already exists for this researcher and purpose",
            "consent_id": existing.id
        }), 409

    consent = Consent(
        patient_id=patient.id,
        grantee_user_id=researcher.id,
        granted_by_user_id=patient_user_id,
        purpose=purpose,
        status="active",
        expires_at=expires_at
    )

    db.session.add(consent)
    db.session.commit()

    return jsonify({
        "message": "Consent granted successfully",
        "consent": consent.to_dict()
    }), 201


# PATIENT: View consent records belonging to their own patient record.
@consents_bp.get("/my")
@roles_required("patient")
def get_my_consents():

    patient_user_id = int(get_jwt_identity())

    patient = Patient.query.filter_by(
        user_id=patient_user_id
    ).first()

    if not patient:
        return jsonify({
            "error": "No patient record is linked to this account"
        }), 404

    consents = Consent.query.filter_by(
        patient_id=patient.id
    ).order_by(Consent.granted_at.desc()).all()

    return jsonify({
        "count": len(consents),
        "consents": [consent.to_dict() for consent in consents]
    }), 200


# PATIENT: Revoke only their own consent.
@consents_bp.post("/<int:consent_id>/revoke")
@roles_required("patient")
def revoke_consent(consent_id):

    patient_user_id = int(get_jwt_identity())

    consent = Consent.query.filter_by(
        id=consent_id,
        granted_by_user_id=patient_user_id
    ).first()

    if not consent:
        return jsonify({
            "error": "Consent not found"
        }), 404

    if consent.status == "revoked":
        return jsonify({
            "error": "Consent has already been revoked"
        }), 409

    consent.status = "revoked"
    consent.revoked_at = datetime.now(timezone.utc)

    db.session.commit()

    return jsonify({
        "message": "Consent revoked successfully",
        "consent": consent.to_dict()
    }), 200


# RESEARCHER: Verify consent granted specifically to the logged-in researcher.
@consents_bp.get("/verify")
@roles_required("researcher")
def verify_consent():

    patient_id_text = request.args.get("patient_id", "")
    purpose = request.args.get("purpose", "").strip().lower()

    if not patient_id_text.isdigit() or purpose not in ALLOWED_PURPOSES:
        return jsonify({
            "error": "A valid patient_id and supported purpose are required"
        }), 400

    patient_id = int(patient_id_text)
    researcher_id = int(get_jwt_identity())

    patient = db.session.get(Patient, patient_id)

    if not patient or not patient.is_active:
        return jsonify({
            "consent_status": "not_found",
            "governance_result": "FAIL"
        }), 200

    # The latest consent decision for this exact scope takes precedence.
    consent = Consent.query.filter_by(
        patient_id=patient_id,
        grantee_user_id=researcher_id,
        purpose=purpose
    ).order_by(Consent.granted_at.desc(), Consent.id.desc()).first()

    if not consent:
        return jsonify({
            "consent_status": "not_found",
            "governance_result": "FAIL"
        }), 200

    now = datetime.now(timezone.utc)

    granted_at = consent.granted_at
    expires_at = consent.expires_at

    if granted_at.tzinfo is None:
        granted_at = granted_at.replace(tzinfo=timezone.utc)
    else:
        granted_at = granted_at.astimezone(timezone.utc)

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    else:
        expires_at = expires_at.astimezone(timezone.utc)

    if consent.status == "revoked" or consent.revoked_at is not None:
        status = "revoked"

    elif consent.status != "active":
        status = "inactive"

    elif granted_at > now:
        status = "not_yet_effective"

    elif expires_at <= now:
        status = "expired"

    else:
        status = "valid"

    return jsonify({
        "consent_status": status,
        "governance_result": (
            "PASS" if status == "valid" else "FAIL"
        ),
        "consent": consent.to_dict()
    }), 200
