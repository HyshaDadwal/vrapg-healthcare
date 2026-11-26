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


def test_revoked_timestamp_fails_even_when_status_is_active(
    app, client, valid_record, researcher_headers
):
    from app import db

    consent = valid_record["consent"]
    consent.status = "active"
    consent.revoked_at = datetime.now(timezone.utc)
    db.session.commit()

    response = _verify(client, valid_record, researcher_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["consent_status"] == "revoked"
    assert data["governance_result"] == "FAIL"


def test_inactive_consent_verification_fails(
    app, client, valid_record, researcher_headers
):
    from app import db

    consent = valid_record["consent"]
    consent.status = "inactive"
    db.session.commit()

    response = _verify(client, valid_record, researcher_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["consent_status"] == "inactive"
    assert data["governance_result"] == "FAIL"

def _patient_headers(app, valid_record):
    from flask_jwt_extended import create_access_token

    with app.app_context():
        patient_user = valid_record["patient_user"]

        token = create_access_token(
            identity=str(patient_user.id),
            additional_claims={"role": "patient"},
        )

    return {"Authorization": f"Bearer {token}"}


def test_patient_can_view_own_safe_consent_details(
    app, client, valid_record
):
    headers = _patient_headers(app, valid_record)

    response = client.get(
        "/api/consents/my",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.get_json()
    assert data["count"] == 1

    consent = data["consents"][0]

    assert consent["researcher_email"] == (
        valid_record["researcher"].email
    )
    assert consent["purpose"] == "diabetes_prediction"
    assert consent["status"] == "active"
    assert "expires_at" in consent
    assert "granted_at" in consent

    assert "patient_id" not in consent
    assert "grantee_user_id" not in consent
    assert "granted_by_user_id" not in consent


def test_inactive_patient_cannot_view_own_consents(
    app, client, valid_record
):
    from app import db

    valid_record["patient"].is_active = False
    db.session.commit()

    headers = _patient_headers(app, valid_record)

    response = client.get(
        "/api/consents/my",
        headers=headers,
    )

    assert response.status_code == 404
