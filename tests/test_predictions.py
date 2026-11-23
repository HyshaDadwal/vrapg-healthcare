from unittest.mock import patch

from app.predictions.models import PredictionAudit
from app.records.encryption import (
    decrypt_record_data,
    encrypt_record_data,
)


def test_admitted_record_runs_prediction_and_saves_audit(
    app,
    client,
    valid_record,
    researcher_headers,
):
    record = valid_record["record"]

    mocked_prediction = {
        "model": "Logistic Regression + Sigmoid",
        "estimated_probability": 0.33,
        "confidence": 0.67,
        "classification_threshold": 0.50,
        "confidence_threshold": 0.80,
        "prediction_decision": "ABSTAIN",
        "predicted_class": None,
        "predicted_label": None,
        "disclaimer": "Research prototype. Not a clinical diagnosis.",
    }

    with patch(
        "app.predictions.routes.predict_record_data",
        return_value=mocked_prediction,
    ) as prediction_mock:

        response = client.post(
            f"/api/predictions/records/{record.id}",
            headers=researcher_headers,
        )

    assert response.status_code == 200

    data = response.get_json()

    assert data["admission_decision"] == "ADMIT"
    assert data["prediction_executed"] is True
    assert data["prediction"]["prediction_decision"] == "ABSTAIN"
    assert data["prediction"]["predicted_class"] is None
    prediction_mock.assert_called_once()

    audit = PredictionAudit.query.one()

    assert audit.admission_decision == "ADMIT"
    assert audit.prediction_executed is True
    assert audit.prediction_decision == "ABSTAIN"
    assert audit.predicted_class is None
    assert audit.estimated_probability == 0.33
    assert audit.confidence == 0.67


def test_review_record_does_not_run_prediction(
    app,
    client,
    valid_record,
    researcher_headers,
):
    from app.records.integrity import (
        build_integrity_payload,
        calculate_record_hash,
    )

    record = valid_record["record"]

    record_data = decrypt_record_data(
        envelope=record.record_data,
        record_id=record.id,
        patient_id=record.patient_id,
        record_type=record.record_type,
    )
    record_data["Glucose"] = 0

    payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=record.recorded_at.isoformat() if record.recorded_at else None,
        record_data=record_data,
        created_by_user_id=record.created_by_user_id,
    )
    record.record_hash = calculate_record_hash(payload)

    record.record_data = encrypt_record_data(
        record_data=record_data,
        record_id=record.id,
        patient_id=record.patient_id,
        record_type=record.record_type,
    )

    from app import db
    db.session.commit()

    with patch(
        "app.predictions.routes.predict_record_data",
        side_effect=AssertionError("Model must not run for REVIEW"),
    ) as prediction_mock:
        response = client.post(
            f"/api/predictions/records/{record.id}",
            headers=researcher_headers,
        )

    assert response.status_code == 200
    data = response.get_json()

    assert data["admission_decision"] == "REVIEW"
    assert data["prediction_executed"] is False
    assert data["prediction_decision"] is None
    prediction_mock.assert_not_called()

    audit = PredictionAudit.query.one()
    assert audit.admission_decision == "REVIEW"
    assert audit.prediction_executed is False


def test_rejected_record_does_not_run_prediction(
    app,
    client,
    valid_record,
    researcher_headers,
):
    consent = valid_record["consent"]
    consent.status = "revoked"

    from app import db
    db.session.commit()

    record = valid_record["record"]

    with patch(
        "app.predictions.routes.predict_record_data",
        side_effect=AssertionError("Model must not run for REJECT"),
    ) as prediction_mock:
        response = client.post(
            f"/api/predictions/records/{record.id}",
            headers=researcher_headers,
        )

    assert response.status_code == 200
    data = response.get_json()

    assert data["admission_decision"] == "REJECT"
    assert data["prediction_executed"] is False
    assert data["prediction_decision"] is None
    prediction_mock.assert_not_called()

    audit = PredictionAudit.query.one()
    assert audit.admission_decision == "REJECT"
    assert audit.prediction_executed is False
