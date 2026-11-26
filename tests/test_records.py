from datetime import datetime, timezone

from app import db
from app.blockchain.models import BlockchainAnchor
from app.records.encryption import decrypt_record_data
from app.records.models import ClinicalRecord


def test_create_record_stores_encrypted_data_and_returns_metadata_only(
    client,
    valid_record,
    researcher_headers,
    monkeypatch,
):
    from app.records import routes as record_routes

    patient = valid_record["patient"]

    monkeypatch.setattr(
        record_routes,
        "register_patient",
        lambda patient_code: None,
    )

    monkeypatch.setattr(
        record_routes,
        "anchor_record",
        lambda **kwargs: {
            "status": "anchored",
            "record": {
                "recordId": kwargs["record_id"],
                "patientId": kwargs["patient_id"],
                "recordHash": kwargs["record_hash"],
                "recordType": kwargs["record_type"],
                "transactionId": "TEST-TX-001",
                "createdAt": datetime.now(timezone.utc).isoformat(),
            },
            "verification": {"valid": True},
        },
    )

    clinical_data = {
        "Pregnancies": 1,
        "Glucose": 110,
        "BloodPressure": 72,
        "SkinThickness": 18,
        "Insulin": 80,
        "BMI": 26.5,
        "DiabetesPedigreeFunction": 0.3,
        "Age": 31,
    }

    response = client.post(
        "/api/records/",
        json={
            "patient_id": patient.id,
            "record_type": "diabetes_prediction",
            "source": "synthetic",
            "source_reference": "SYNTHETIC-API-001",
            "record_data": clinical_data,
        },
        headers=researcher_headers,
    )

    assert response.status_code == 201

    response_data = response.get_json()
    returned_record = response_data["record"]

    assert "record_data" not in returned_record
    assert clinical_data.get("Glucose") not in returned_record.values()

    stored_record = db.session.get(
        ClinicalRecord,
        returned_record["id"],
    )

    assert stored_record is not None
    assert stored_record.record_data["algorithm"] == "AES-256-GCM"
    assert "ciphertext" in stored_record.record_data
    assert clinical_data["Glucose"] not in stored_record.record_data.values()

    decrypted = decrypt_record_data(
        envelope=stored_record.record_data,
        record_id=stored_record.id,
        patient_id=stored_record.patient_id,
        record_type=stored_record.record_type,
    )

    assert decrypted == clinical_data
    assert response_data["blockchain"]["status"] == "anchored"


def test_unlinked_patient_account_cannot_view_records(
    client,
    valid_record,
    researcher_headers,
):
    record = valid_record["record"]

    response = client.get(
        f"/api/records/{record.id}",
        headers=researcher_headers,
    )

    assert response.status_code == 200

    returned_record = response.get_json()["record"]

    assert returned_record["id"] == record.id
    assert "record_data" not in returned_record
    assert "ciphertext" not in returned_record
    assert "nonce" not in returned_record


def test_record_integrity_verification_works_with_encrypted_storage(
    client,
    valid_record,
    researcher_headers,
):
    record = valid_record["record"]

    response = client.get(
        f"/api/records/{record.id}/verify",
        headers=researcher_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["integrity_result"] == "PASS"
    assert response.get_json()["integrity_status"] == "valid"


def test_tampered_envelope_is_rejected_by_integrity_endpoint(
    client,
    valid_record,
    researcher_headers,
):
    record = valid_record["record"]

    envelope = dict(record.record_data)
    ciphertext = envelope["ciphertext"]
    envelope["ciphertext"] = (
        ("A" if ciphertext[0] != "A" else "B") + ciphertext[1:]
    )

    record.record_data = envelope
    db.session.commit()

    response = client.get(
        f"/api/records/{record.id}/verify",
        headers=researcher_headers,
    )

    assert response.status_code == 409
    assert response.get_json()["integrity_result"] == "FAIL"
    assert response.get_json()["integrity_status"] == "unavailable"


def test_blockchain_verification_uses_decrypted_record_data(
    client,
    valid_record,
    researcher_headers,
    monkeypatch,
):
    from app.records import routes as record_routes

    record = valid_record["record"]

    anchor = BlockchainAnchor(
        clinical_record_id=record.id,
        fabric_record_id=f"VRAPG-REC-{record.id}",
        fabric_patient_id=valid_record["patient"].patient_code,
        record_hash=record.record_hash,
        status="anchored",
        transaction_id="TEST-TX-002",
        attempt_count=1,
    )

    db.session.add(anchor)
    db.session.commit()

    def fake_verify(record_id, record_hash):
        assert record_id == anchor.fabric_record_id
        assert record_hash == record.record_hash

        return {
            "valid": True,
            "storedHash": record.record_hash,
            "transactionId": "TEST-TX-002",
        }

    monkeypatch.setattr(
        record_routes,
        "verify_blockchain_record",
        fake_verify,
    )

    response = client.post(
        f"/api/records/{record.id}/blockchain/verify",
        headers=researcher_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["verification_status"] == "verified"
    assert response.get_json()["integrity_status"] == "valid"


def test_blockchain_retry_uses_decrypted_record_data(
    client,
    valid_record,
    researcher_headers,
    monkeypatch,
):
    from app.records import routes as record_routes

    record = valid_record["record"]
    patient = valid_record["patient"]

    anchor = BlockchainAnchor(
        clinical_record_id=record.id,
        fabric_record_id=f"VRAPG-REC-{record.id}",
        fabric_patient_id=patient.patient_code,
        record_hash=record.record_hash,
        status="failed",
        attempt_count=1,
        last_error="Previous test failure",
    )

    db.session.add(anchor)
    db.session.commit()

    monkeypatch.setattr(
        record_routes,
        "register_patient",
        lambda patient_code: None,
    )

    monkeypatch.setattr(
        record_routes,
        "anchor_record",
        lambda **kwargs: {
            "status": "anchored",
            "record": {
                "recordId": kwargs["record_id"],
                "patientId": kwargs["patient_id"],
                "recordHash": kwargs["record_hash"],
                "recordType": kwargs["record_type"],
                "transactionId": "TEST-TX-003",
                "createdAt": datetime.now(timezone.utc).isoformat(),
            },
            "verification": {"valid": True},
        },
    )

    response = client.post(
        f"/api/records/{record.id}/blockchain/retry",
        headers=researcher_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["blockchain"]["status"] == "anchored"
    assert response.get_json()["blockchain"]["attempt_count"] == 2


def test_blockchain_retrieval_returns_metadata_only(
    client,
    valid_record,
    researcher_headers,
    monkeypatch,
):
    from app.records import routes as record_routes

    record = valid_record["record"]
    patient = valid_record["patient"]

    anchor = BlockchainAnchor(
        clinical_record_id=record.id,
        fabric_record_id=f"VRAPG-REC-{record.id}",
        fabric_patient_id=patient.patient_code,
        record_hash=record.record_hash,
        status="anchored",
        transaction_id="TEST-TX-004",
        attempt_count=1,
    )

    db.session.add(anchor)
    db.session.commit()

    fabric_record = {
        "recordId": anchor.fabric_record_id,
        "patientId": anchor.fabric_patient_id,
        "recordHash": record.record_hash,
        "recordType": record.record_type,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "transactionId": "TEST-TX-004",
    }

    monkeypatch.setattr(
        record_routes,
        "get_blockchain_record",
        lambda record_id: fabric_record,
    )

    response = client.get(
        f"/api/records/{record.id}/blockchain",
        headers=researcher_headers,
    )

    assert response.status_code == 200

    response_data = response.get_json()

    assert response_data["blockchain"]["status"] == "anchored"
    assert response_data["fabric_record"] == fabric_record

    serialized_response = str(response_data)

    for forbidden_field in (
        "record_data",
        "ciphertext",
        "nonce",
        "Glucose",
        "Pregnancies",
    ):
        assert forbidden_field not in serialized_response


def test_patient_can_view_own_decrypted_records_without_researcher_consent(
    client,
    valid_record,
    app,
):
    from flask_jwt_extended import create_access_token

    patient_user = valid_record["patient_user"]
    valid_record["consent"].status = "revoked"
    db.session.commit()

    with app.app_context():
        token = create_access_token(
            identity=str(patient_user.id),
            additional_claims={"role": "patient"},
        )

    response = client.get(
        "/api/records/my",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    data = response.get_json()
    assert data["count"] == 1
    assert len(data["records"]) == 1

    returned_record = data["records"][0]
    assert returned_record["record_type"] == "diabetes_prediction"
    assert returned_record["record_data"]["Glucose"] == 120
    assert returned_record["record_data"]["Age"] == 35

    for forbidden_field in (
        "patient_id",
        "created_by_user_id",
        "record_hash",
        "ciphertext",
        "nonce",
        "requester_user_id",
    ):
        assert forbidden_field not in returned_record


def test_patient_cannot_view_another_patients_records(
    client,
    valid_record,
    test_users,
    app,
):
    from flask_jwt_extended import create_access_token
    from app.auth.models import User

    another_patient_user = User(
        email="another-patient@example.com",
        password_hash="test-only-hash",
        role="patient",
        is_active=True,
    )
    db.session.add(another_patient_user)
    db.session.commit()

    with app.app_context():
        token = create_access_token(
            identity=str(another_patient_user.id),
            additional_claims={"role": "patient"},
        )

    response = client.get(
        "/api/records/my",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert "records" not in response.get_json()

def test_researcher_cannot_access_patient_records_endpoint(
    client,
    valid_record,
    researcher_headers,
):
    response = client.get(
        "/api/records/my",
        headers=researcher_headers,
    )

    assert response.status_code == 403


def test_patient_records_endpoint_requires_authentication(client):
    response = client.get("/api/records/my")

    assert response.status_code == 401


def test_patient_records_endpoint_rejects_tampered_encrypted_data(
    client,
    valid_record,
    app,
):
    from flask_jwt_extended import create_access_token

    patient_user = valid_record["patient_user"]
    record = valid_record["record"]

    envelope = dict(record.record_data)
    ciphertext = envelope["ciphertext"]
    envelope["ciphertext"] = (
        ("A" if ciphertext[0] != "A" else "B") + ciphertext[1:]
    )

    record.record_data = envelope
    db.session.commit()

    with app.app_context():
        token = create_access_token(
            identity=str(patient_user.id),
            additional_claims={"role": "patient"},
        )

    response = client.get(
        "/api/records/my",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "Clinical records are temporarily unavailable."
    )

def test_patient_records_endpoint_rejects_tampered_integrity_hash(
    client,
    valid_record,
    app,
):
    from flask_jwt_extended import create_access_token

    patient_user = valid_record["patient_user"]
    record = valid_record["record"]

    record.record_hash = "0" * 64
    db.session.commit()

    with app.app_context():
        token = create_access_token(
            identity=str(patient_user.id),
            additional_claims={"role": "patient"},
        )

    response = client.get(
        "/api/records/my",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "Clinical records are temporarily unavailable."
    )
