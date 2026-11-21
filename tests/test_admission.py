from app.admission.service import evaluate_record_admission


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


def test_modified_record_fails_integrity(app, valid_record):
    record = valid_record["record"]

    # Change the clinical data without updating the stored hash.
    record.record_data = {
        **record.record_data,
        "Glucose": 121,
    }

    from app import db
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "FAIL"


def test_zero_glucose_requires_review(app, valid_record):
    from app import db
    from app.records.integrity import (
        build_integrity_payload,
        calculate_record_hash,
    )

    record = valid_record["record"]
    record.record_data = {
        **record.record_data,
        "Glucose": 0,
    }

    payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=None,
        record_data=record.record_data,
        created_by_user_id=record.created_by_user_id,
    )
    record.record_hash = calculate_record_hash(payload)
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
    from app import db
    from app.records.integrity import (
        build_integrity_payload,
        calculate_record_hash,
    )

    record = valid_record["record"]
    record.record_data = {
        **record.record_data,
        "Glucose": 301,
    }

    payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=None,
        record_data=record.record_data,
        created_by_user_id=record.created_by_user_id,
    )
    record.record_hash = calculate_record_hash(payload)
    db.session.commit()

    result, status_code = evaluate_record_admission(
        record_id=record.id,
        requester_id=valid_record["researcher"].id,
    )

    assert status_code == 200
    assert result["admission_decision"] == "REJECT"
    assert result["checks"]["integrity"]["status"] == "PASS"
    assert result["checks"]["clinical_input"]["status"] == "FAIL"
