import math
from datetime import timezone

import pytest

from app.admission.service import (
    check_clinical_input,
    evaluate_record_admission,
)
from app.records.encryption import (
    decrypt_record_data,
    encrypt_record_data,
)
from app.records.integrity import (
    build_integrity_payload,
    calculate_record_hash,
)



def _get_record_data(record):
    return decrypt_record_data(
        envelope=record.record_data,
        record_id=record.id,
        patient_id=record.patient_id,
        record_type=record.record_type,
    )



def _set_record_data(record, data, update_hash=False):
    record.record_data = encrypt_record_data(
        record_data=data,
        record_id=record.id,
        patient_id=record.patient_id,
        record_type=record.record_type,
    )

    if update_hash:
        recorded_at = (
            record.recorded_at.astimezone(timezone.utc).isoformat()
            if record.recorded_at else None
        )

        payload = build_integrity_payload(
            patient_id=record.patient_id,
            record_type=record.record_type,
            source=record.source,
            source_reference=record.source_reference,
            recorded_at=recorded_at,
            record_data=data,
            created_by_user_id=record.created_by_user_id,
        )

        record.record_hash = calculate_record_hash(payload)



def test_valid_record_is_admitted(app, valid_record):
    record = valid_record["record"]
    researcher = valid_record["researcher"]

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=researcher.id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "ADMIT"
    assert result["governance_result"] == "PASS"
    assert result["clinical_result"] == "PASS"
    assert result["prediction_executed"] is False

    for check in result["checks"].values():
        assert check["status"] == "PASS"



def test_revoked_consent_rejects_record(app, valid_record):
    consent = valid_record["consent"]
    consent.status = "revoked"

    from app import db
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["consent"]["status"] == "FAIL"
    assert result["checks"]["integrity"]["status"] == "NOT_EVALUATED"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"



def test_modified_record_fails_integrity(app, valid_record):
    record = valid_record["record"]

    modified_data = {
        **_get_record_data(record),
        "Glucose": 121,
    }

    # Re-encrypt but deliberately retain the original integrity hash.
    _set_record_data(record, modified_data)

    from app import db
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "FAIL"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"



def test_zero_glucose_requires_review(app, valid_record):
    record = valid_record["record"]

    modified_data = {
        **_get_record_data(record),
        "Glucose": 0,
    }

    _set_record_data(record, modified_data, update_hash=True)

    from app import db
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REVIEW"
    assert result["checks"]["integrity"]["status"] == "PASS"
    assert result["checks"]["clinical_input"]["status"] == "REVIEW"



def test_out_of_range_glucose_rejects_record(app, valid_record):
    record = valid_record["record"]

    modified_data = {
        **_get_record_data(record),
        "Glucose": 301,
    }

    _set_record_data(record, modified_data, update_hash=True)

    from app import db
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "PASS"
    assert result["checks"]["clinical_input"]["status"] == "FAIL"


def test_future_dated_consent_rejects_record(app, valid_record):
    from datetime import datetime, timedelta, timezone

    from app import db

    consent = valid_record["consent"]
    consent.granted_at = datetime.now(timezone.utc) + timedelta(days=1)
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["consent"]["status"] == "FAIL"
    assert result["checks"]["integrity"]["status"] == "NOT_EVALUATED"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"


def _assert_provenance_rejection(valid_record):
    from app import db

    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["governance_result"] == "FAIL"
    assert result["checks"]["provenance"]["status"] == "FAIL"
    assert result["checks"]["integrity"]["status"] == "NOT_EVALUATED"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"
    assert result["prediction_executed"] is False


def test_non_synthetic_record_source_rejects_record(app, valid_record):
    valid_record["record"].source = "external"

    _assert_provenance_rejection(valid_record)


def test_non_synthetic_patient_source_rejects_record(app, valid_record):
    valid_record["patient"].source = "external"

    _assert_provenance_rejection(valid_record)


def test_empty_source_reference_rejects_record(app, valid_record):
    valid_record["record"].source_reference = ""

    _assert_provenance_rejection(valid_record)


def test_invalid_source_reference_prefix_rejects_record(app, valid_record):
    valid_record["record"].source_reference = "EXTERNAL-TEST-001"

    _assert_provenance_rejection(valid_record)


def test_synthetic_prefix_without_identifier_rejects_record(app, valid_record):
    valid_record["record"].source_reference = "SYNTHETIC-"

    _assert_provenance_rejection(valid_record)


def test_non_ascii_record_hash_fails_integrity_safely(app, valid_record):
    from app import db

    record = valid_record["record"]
    record.record_hash = "é" * 64
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "FAIL"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"
    assert result["prediction_executed"] is False


def test_extremely_large_integer_rejects_record_without_crashing(
    app,
    valid_record,
):
    from app import db

    record = valid_record["record"]
    modified_data = {
        **_get_record_data(record),
        "Pregnancies": 10**400,
    }

    _set_record_data(record, modified_data, update_hash=True)
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "PASS"
    assert result["checks"]["clinical_input"]["status"] == "FAIL"
    assert result["prediction_executed"] is False


@pytest.mark.parametrize(
    "invalid_value",
    [
        True,
        False,
        "120",
        None,
    ],
)
def test_clinical_input_rejects_non_numeric_values(invalid_value):
    data = {
        "Pregnancies": 2,
        "Glucose": 120,
        "BloodPressure": 70,
        "SkinThickness": 20,
        "Insulin": 80,
        "BMI": 28.5,
        "DiabetesPedigreeFunction": 0.45,
        "Age": 35,
    }
    data["Glucose"] = invalid_value

    result = check_clinical_input(data)

    assert result["status"] == "FAIL"


@pytest.mark.parametrize(
    "invalid_value",
    [
        math.nan,
        math.inf,
        -math.inf,
    ],
)
def test_clinical_input_rejects_non_finite_values(invalid_value):
    data = {
        "Pregnancies": 2,
        "Glucose": invalid_value,
        "BloodPressure": 70,
        "SkinThickness": 20,
        "Insulin": 80,
        "BMI": 28.5,
        "DiabetesPedigreeFunction": 0.45,
        "Age": 35,
    }

    result = check_clinical_input(data)

    assert result["status"] == "FAIL"
    assert "finite" in result["reason"]


def test_clinical_input_missing_feature_requires_review():
    data = {
        "Pregnancies": 2,
        "Glucose": 120,
        "BloodPressure": 70,
        "SkinThickness": 20,
        "Insulin": 80,
        "BMI": 28.5,
        "Age": 35,
    }

    result = check_clinical_input(data)

    assert result["status"] == "REVIEW"
    assert "DiabetesPedigreeFunction" in result["reason"]


def test_clinical_input_unexpected_feature_requires_review():
    data = {
        "Pregnancies": 2,
        "Glucose": 120,
        "BloodPressure": 70,
        "SkinThickness": 20,
        "Insulin": 80,
        "BMI": 28.5,
        "DiabetesPedigreeFunction": 0.45,
        "Age": 35,
        "ExtraFeature": 10,
    }

    result = check_clinical_input(data)

    assert result["status"] == "REVIEW"
    assert "ExtraFeature" in result["reason"]


def test_inactive_requester_is_unauthorized(app, valid_record):
    from app import db

    researcher = valid_record["researcher"]
    researcher.is_active = False
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=researcher.id,
    )

    assert result is None
    assert status_code == 401


def test_patient_role_cannot_evaluate_record(app, valid_record):
    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=valid_record["patient_user"].id,
    )

    assert result is None
    assert status_code == 403


def test_active_admin_can_evaluate_record(app, valid_record):
    from app import db

    researcher = valid_record["researcher"]
    researcher.role = "admin"
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=researcher.id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "ADMIT"
    assert result["prediction_executed"] is False


@pytest.mark.parametrize("failure_type", ["consent", "provenance"])
def test_governance_failure_prevents_decryption(
    app,
    valid_record,
    monkeypatch,
    failure_type,
):
    from app import db
    import app.admission.service as admission_service

    if failure_type == "consent":
        valid_record["consent"].status = "revoked"
    else:
        valid_record["record"].source = "external"

    db.session.commit()

    def unexpected_decryption(*args, **kwargs):
        raise AssertionError(
            "Clinical data must not be decrypted after governance failure."
        )

    monkeypatch.setattr(
        admission_service,
        "decrypt_record_data",
        unexpected_decryption,
    )

    result, status_code = evaluate_record_admission(
        record_id=valid_record["record"].id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "NOT_EVALUATED"
    assert result["checks"]["clinical_input"]["status"] == "NOT_EVALUATED"
    assert result["prediction_executed"] is False
