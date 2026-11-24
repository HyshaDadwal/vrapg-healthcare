
import hmac
import math
from datetime import datetime, timezone

from app import db
from app.auth.models import User
from app.consents.models import Consent
from app.patients.models import Patient
from app.records.models import ClinicalRecord
from app.records.encryption import decrypt_record_data
from app.records.integrity import (
    calculate_record_hash,
    build_integrity_payload,
)


PURPOSE = "diabetes_prediction"

EXPECTED_FEATURES = {
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
}

# These zero values are treated as missing in the PIMA dataset.
ZERO_AS_MISSING = {
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
}

# Broad input sanity limits for this prototype.
FEATURE_RANGES = {
    "Pregnancies": (0, 20),
    "Glucose": (1, 300),
    "BloodPressure": (1, 200),
    "SkinThickness": (1, 100),
    "Insulin": (1, 1000),
    "BMI": (1, 80),
    "DiabetesPedigreeFunction": (0, 3),
    "Age": (1, 120),
}


def check_consent(patient_id, researcher_id):
    consent = (
        Consent.query
        .filter_by(
            patient_id=patient_id,
            grantee_user_id=researcher_id,
            purpose=PURPOSE,
        )
        .order_by(Consent.granted_at.desc(), Consent.id.desc())
        .first()
    )

    if consent is None:
        return {
            "status": "FAIL",
            "reason": "No consent exists for this patient, researcher and purpose.",
        }

    now = datetime.now(timezone.utc)

    if consent.status != "active" or consent.revoked_at is not None:
        return {
            "status": "FAIL",
            "reason": "Consent is not active or has been revoked.",
        }

    granted_at = consent.granted_at

    if granted_at.tzinfo is None:
        granted_at = granted_at.replace(tzinfo=timezone.utc)
    else:
        granted_at = granted_at.astimezone(timezone.utc)

    if granted_at > now:
        return {
            "status": "FAIL",
            "reason": "Consent is not yet effective.",
        }

    expires_at = consent.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    else:
        expires_at = expires_at.astimezone(timezone.utc)

    if expires_at <= now:
        return {
            "status": "FAIL",
            "reason": "Consent has expired.",
        }

    return {
        "status": "PASS",
        "reason": "Active, effective and unexpired consent matches the patient, researcher and purpose.",
        "consent_id": consent.id,
    }


def check_provenance(record, patient):
    # Prototype policy: only explicitly labelled synthetic test records
    # are admitted. This is not independent verification of a real source.
    valid_synthetic_record = (
        record.source == "synthetic"
        and patient.source == "synthetic"
        and bool(record.source_reference)
        and record.source_reference.startswith("SYNTHETIC-")
    )

    if valid_synthetic_record:
        return {
            "status": "PASS",
            "reason": (
                "Record is consistently labelled as synthetic test data. "
                "External source authenticity is not verified."
            ),
        }

    return {
        "status": "FAIL",
        "reason": "Record does not satisfy the prototype's synthetic-source policy.",
    }



def check_integrity(record, record_data):
    recorded_at_utc = (
        record.recorded_at.astimezone(timezone.utc).isoformat()
        if record.recorded_at else None
    )

    payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=recorded_at_utc,
        record_data=record_data,
        created_by_user_id=record.created_by_user_id,
    )

    calculated_hash = calculate_record_hash(payload)
    valid = hmac.compare_digest(record.record_hash, calculated_hash)

    return {
        "status": "PASS" if valid else "FAIL",
        "reason": (
            "Record hash matches."
            if valid else
            "Record hash does not match the current record contents."
        ),
        "stored_hash": record.record_hash,
        "calculated_hash": calculated_hash,
    }


def check_clinical_input(data):

    if not isinstance(data, dict):
        return {
            "status": "FAIL",
            "reason": "Clinical input must be a JSON object.",
        }

    supplied_features = set(data.keys())
    missing = sorted(EXPECTED_FEATURES - supplied_features)
    unexpected = sorted(supplied_features - EXPECTED_FEATURES)

    review_reasons = []

    if missing:
        review_reasons.append(
            f"Missing features: {', '.join(missing)}"
        )

    if unexpected:
        review_reasons.append(
            f"Unexpected features: {', '.join(unexpected)}"
        )

    for feature in EXPECTED_FEATURES.intersection(supplied_features):
        value = data[feature]

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return {
                "status": "FAIL",
                "reason": f"{feature} must be a numeric value.",
            }

        if not math.isfinite(float(value)):
            return {
                "status": "FAIL",
                "reason": f"{feature} must be finite.",
            }

        # Zero in these PIMA fields is treated as potentially missing.
        if feature in ZERO_AS_MISSING and value == 0:
            review_reasons.append(
                f"{feature}=0 is treated as a potentially missing value."
            )
            continue

        minimum, maximum = FEATURE_RANGES[feature]

        if value < minimum or value > maximum:
            return {
                "status": "FAIL",
                "reason": (
                    f"{feature} is outside the prototype's "
                    f"accepted range ({minimum} to {maximum})."
                ),
            }

    if review_reasons:
        return {
            "status": "REVIEW",
            "reason": " ".join(review_reasons),
        }

    return {
        "status": "PASS",
        "reason": "All required diabetes prediction inputs passed validation.",
    }


def evaluate_record_admission(record_id, requester_id):
    requester = db.session.get(User, requester_id)

    if requester is None or not requester.is_active:
        return None, 401

    if requester.role not in ("researcher", "admin"):
        return None, 403

    record = db.session.get(ClinicalRecord, record_id)

    if record is None:
        return {
            "error": "Clinical record not found."
        }, 404

    patient = db.session.get(Patient, record.patient_id)

    if patient is None or not patient.is_active:
        return {
            "error": "Patient record is unavailable."
        }, 404

    checks = {
        "authorization": {
            "status": "PASS",
            "reason": "Requester is active and has an allowed role.",
        },
        "consent": check_consent(record.patient_id, requester.id),
        "provenance": check_provenance(record, patient),
        "integrity": {
            "status": "NOT_EVALUATED",
            "reason": "Integrity verification has not been performed.",
        },
        "clinical_input": {
            "status": "NOT_EVALUATED",
            "reason": "Clinical validation has not been performed.",
        },
    }

    # Governance checks must pass before encrypted clinical data is accessed.
    preliminary_statuses = [
        checks["authorization"]["status"],
        checks["consent"]["status"],
        checks["provenance"]["status"],
    ]

    if "FAIL" in preliminary_statuses:
        governance_result = "FAIL"
    elif "REVIEW" in preliminary_statuses:
        governance_result = "REVIEW"
    else:
        governance_result = "PASS"

    if governance_result == "PASS":
        try:
            record_data = decrypt_record_data(
                envelope=record.record_data,
                record_id=record.id,
                patient_id=record.patient_id,
                record_type=record.record_type,
            )
        except (ValueError, RuntimeError):
            checks["integrity"] = {
                "status": "FAIL",
                "reason": (
                    "Encrypted clinical data could not be authenticated "
                    "or decrypted."
                ),
            }
            governance_result = "FAIL"
        else:
            checks["integrity"] = check_integrity(record, record_data)

            if checks["integrity"]["status"] == "PASS":
                checks["clinical_input"] = check_clinical_input(record_data)

            governance_statuses = [
                checks["authorization"]["status"],
                checks["consent"]["status"],
                checks["provenance"]["status"],
                checks["integrity"]["status"],
            ]

            if "FAIL" in governance_statuses:
                governance_result = "FAIL"
            elif "REVIEW" in governance_statuses:
                governance_result = "REVIEW"
            else:
                governance_result = "PASS"

    clinical_result = checks["clinical_input"]["status"]

    if governance_result == "FAIL" or clinical_result == "FAIL":
        decision = "REJECT"
    elif governance_result == "REVIEW" or clinical_result == "REVIEW":
        decision = "REVIEW"
    else:
        decision = "ADMIT"

    return {
        "record_id": record.id,
        "patient_id": record.patient_id,
        "purpose": PURPOSE,
        "governance_result": governance_result,
        "clinical_result": clinical_result,
        "admission_decision": decision,
        "checks": checks,
        "prediction_executed": False,
        "message": (
            "Record admitted for the specified prediction task."
            if decision == "ADMIT"
            else "Prediction must not proceed for this record."
        ),
    }, 200
