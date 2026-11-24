from datetime import datetime, timedelta, timezone


def _verify(client, valid_record, researcher_headers):
    patient = valid_record["patient"]

    return client.get(
        "/api/consents/verify",
        query_string={
            "patient_id": patient.id,
            "purpose": "diabetes_prediction",
        },
        headers=researcher_headers,
    )


def test_valid_consent_verification(
    app, client, valid_record, researcher_headers
):
    response = _verify(client, valid_record, researcher_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["consent_status"] == "valid"
    assert data["governance_result"] == "PASS"


def test_future_dated_consent_verification_fails(
    app, client, valid_record, researcher_headers
):
    from app import db

    consent = valid_record["consent"]
    consent.granted_at = datetime.now(timezone.utc) + timedelta(days=1)
    db.session.commit()

    response = _verify(client, valid_record, researcher_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["consent_status"] == "not_yet_effective"
    assert data["governance_result"] == "FAIL"
