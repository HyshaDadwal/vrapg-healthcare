import base64

import pytest


@pytest.fixture
def app(monkeypatch):
    # Isolate tests from the real PostgreSQL database and secrets.
    monkeypatch.setenv("SECRET_KEY", "test-only-flask-secret-key-at-least-32-bytes-long")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-bytes-long")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv(
        "CLINICAL_DATA_ENCRYPTION_KEY",
        base64.b64encode(bytes(range(32))).decode("ascii"),
    )

    from app import create_app, db

    flask_app = create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.app_context():
        db.create_all()

        yield flask_app

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def test_users(app):
    from app import db
    from app.auth.models import User

    researcher = User(
        email="researcher-test@example.com",
        password_hash="test-only-hash",
        role="researcher",
        is_active=True,
    )

    patient_user = User(
        email="patient-test@example.com",
        password_hash="test-only-hash",
        role="patient",
        is_active=True,
    )

    db.session.add_all([researcher, patient_user])
    db.session.commit()

    return {
        "researcher": researcher,
        "patient_user": patient_user,
    }


@pytest.fixture
def valid_record(app, test_users):
    from datetime import datetime, timedelta, timezone

    from app import db
    from app.patients.models import Patient
    from app.consents.models import Consent
    from app.records.models import ClinicalRecord
    from app.records.encryption import encrypt_record_data
    from app.records.integrity import (
        build_integrity_payload,
        calculate_record_hash,
    )

    researcher = test_users["researcher"]
    patient_user = test_users["patient_user"]

    patient = Patient(
        patient_code="VRAPG-TEST-P001",
        source="synthetic",
        created_by_user_id=researcher.id,
        user_id=patient_user.id,
        is_active=True,
    )

    db.session.add(patient)
    db.session.flush()

    consent = Consent(
        patient_id=patient.id,
        grantee_user_id=researcher.id,
        granted_by_user_id=patient_user.id,
        purpose="diabetes_prediction",
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=30),
    )

    record_data = {
        "Pregnancies": 2,
        "Glucose": 120,
        "BloodPressure": 70,
        "SkinThickness": 20,
        "Insulin": 79,
        "BMI": 28.5,
        "DiabetesPedigreeFunction": 0.45,
        "Age": 35,
    }

    payload = build_integrity_payload(
        patient_id=patient.id,
        record_type="diabetes_prediction",
        source="synthetic",
        source_reference="SYNTHETIC-TEST-001",
        recorded_at=None,
        record_data=record_data,
        created_by_user_id=researcher.id,
    )

    record = ClinicalRecord(
        patient_id=patient.id,
        record_type="diabetes_prediction",
        source="synthetic",
        source_reference="SYNTHETIC-TEST-001",
        recorded_at=None,
        record_data=record_data,
        record_hash=calculate_record_hash(payload),
        created_by_user_id=researcher.id,
    )

    db.session.add_all([consent, record])
    db.session.flush()

    record.record_data = encrypt_record_data(
        record_data=record_data,
        record_id=record.id,
        patient_id=patient.id,
        record_type=record.record_type,
    )

    db.session.commit()

    return {
        "patient": patient,
        "consent": consent,
        "record": record,
        "researcher": researcher,
        "patient_user": patient_user,
    }


@pytest.fixture
def researcher_headers(app, test_users):
    from flask_jwt_extended import create_access_token

    with app.app_context():
        researcher = test_users["researcher"]

        token = create_access_token(
            identity=str(researcher.id),
            additional_claims={"role": "researcher"},
        )

    return {"Authorization": f"Bearer {token}"}
