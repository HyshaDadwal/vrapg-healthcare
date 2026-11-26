
from datetime import datetime, timezone
import hmac

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity

from app import db
from app.auth.decorators import roles_required
from app.patients.models import Patient
from app.records.models import ClinicalRecord
from app.records.encryption import encrypt_record_data, decrypt_record_data

from app.blockchain.models import BlockchainAnchor
from app.blockchain.service import (
    register_patient,
    anchor_record,
    get_blockchain_record,
    verify_blockchain_record
)

from app.records.integrity import (
    calculate_record_hash,
    build_integrity_payload
)


records_bp = Blueprint("records", __name__)


def parse_recorded_at(value):
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("recorded_at must be an ISO-8601 string")

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at must include a timezone")

    return parsed.astimezone(timezone.utc)


@records_bp.route("/", methods=["POST"])
@roles_required("researcher", "admin")
def create_record():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON object is required"}), 400

    patient_id = data.get("patient_id")
    record_type = data.get("record_type")
    record_data = data.get("record_data")
    source = data.get("source", "synthetic")
    source_reference = data.get("source_reference")

    if isinstance(patient_id, bool) or not isinstance(patient_id, int):
        return jsonify({"error": "patient_id must be an integer"}), 400

    if not isinstance(record_type, str) or not record_type.strip():
        return jsonify({"error": "record_type is required"}), 400

    if source != "synthetic":
        return jsonify({
            "error": "Only synthetic records are accepted currently"
        }), 400

    if not isinstance(record_data, dict) or not record_data:
        return jsonify({
            "error": "record_data must be a non-empty JSON object"
        }), 400

    if source_reference is not None and not isinstance(source_reference, str):
        return jsonify({"error": "source_reference must be a string"}), 400

    patient = db.session.get(Patient, patient_id)

    if not patient or not patient.is_active:
        return jsonify({"error": "Active patient not found"}), 404

    try:
        recorded_at = parse_recorded_at(data.get("recorded_at"))
    except (ValueError, TypeError):
        return jsonify({
            "error": "recorded_at must be a valid timezone-aware ISO-8601 timestamp"
        }), 400

    user_id = int(get_jwt_identity())

    integrity_payload = build_integrity_payload(
        patient_id=patient.id,
        record_type=record_type.strip(),
        source=source,
        source_reference=source_reference,
        recorded_at=recorded_at.isoformat() if recorded_at else None,
        record_data=record_data,
        created_by_user_id=user_id
    )

    record_hash = calculate_record_hash(integrity_payload)

    record = ClinicalRecord(
        patient_id=patient.id,
        record_type=record_type.strip(),
        source=source,
        source_reference=source_reference,
        recorded_at=recorded_at,
        record_data=record_data,
        record_hash=record_hash,
        created_by_user_id=user_id
    )

    try:
        db.session.add(record)
        db.session.flush()

        record.record_data = encrypt_record_data(
            record_data=record_data,
            record_id=record.id,
            patient_id=record.patient_id,
            record_type=record.record_type,
        )

        anchor = BlockchainAnchor(
            clinical_record_id=record.id,
            fabric_record_id=f"VRAPG-REC-{record.id}",
            fabric_patient_id=patient.patient_code,
            record_hash=record_hash,
            status="pending",
            attempt_count=0
        )

        db.session.add(anchor)
        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Unable to register clinical record"
        }), 500

    # Never send non-synthetic patient identifiers to Fabric.
    if patient.source != "synthetic":
        anchor.status = "skipped"
        anchor.last_error = (
            "Fabric anchoring skipped: patient is not synthetic"
        )
        db.session.commit()

    else:
        anchor_id = anchor.id

        try:
            anchor.attempt_count += 1
            db.session.commit()

            register_patient(patient.patient_code)

            gateway_result = anchor_record(
                record_id=anchor.fabric_record_id,
                patient_id=patient.patient_code,
                record_hash=record_hash,
                record_type=record.record_type
            )

            if not isinstance(gateway_result, dict):
                raise RuntimeError(
                    "Fabric Gateway returned an invalid response"
                )

            fabric_record = gateway_result.get("record")
            verification = gateway_result.get("verification")

            if (
                gateway_result.get("status") != "anchored"
                or not isinstance(fabric_record, dict)
                or not isinstance(verification, dict)
                or verification.get("valid") is not True
            ):
                raise RuntimeError(
                    "Fabric anchoring confirmation was incomplete"
                )

            if (
                fabric_record.get("recordId") != anchor.fabric_record_id
                or fabric_record.get("patientId") != patient.patient_code
                or fabric_record.get("recordHash") != record_hash
                or fabric_record.get("recordType") != record.record_type
            ):
                raise RuntimeError(
                    "Fabric record does not match the expected record"
                )

            anchor.status = "anchored"
            anchor.transaction_id = fabric_record.get("transactionId")

            created_at = fabric_record.get("createdAt")

            if created_at:
                anchor.anchored_at = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                )
            else:
                anchor.anchored_at = datetime.now(timezone.utc)

            anchor.last_error = None
            db.session.commit()

        except Exception as error:
            db.session.rollback()

            anchor = db.session.get(BlockchainAnchor, anchor_id)

            if anchor:
                anchor.status = "failed"
                anchor.last_error = str(error)[:1000]
                db.session.commit()

    return jsonify({
        "message": "Clinical record registered successfully",
        "record": record.to_dict(),
        "blockchain": anchor.to_dict()
    }), 201

@records_bp.route("/my", methods=["GET"])
@roles_required("patient")
def get_my_records():
    patient_user_id = int(get_jwt_identity())

    patient = Patient.query.filter_by(
        user_id=patient_user_id,
        is_active=True
    ).first()

    if not patient:
        return jsonify({
            "error": "No active patient profile is linked to this account."
        }), 404

    records = (
        ClinicalRecord.query
        .filter_by(patient_id=patient.id)
        .order_by(ClinicalRecord.created_at.desc())
        .all()
    )

    patient_records = []

    try:
        for record in records:
            record_data = decrypt_record_data(
                envelope=record.record_data,
                record_id=record.id,
                patient_id=record.patient_id,
                record_type=record.record_type,
            )

            integrity_payload = build_integrity_payload(
                patient_id=record.patient_id,
                record_type=record.record_type,
                source=record.source,
                source_reference=record.source_reference,
                recorded_at=(
                    record.recorded_at.astimezone(
                        timezone.utc
                    ).isoformat()
                    if record.recorded_at else None
                ),
                record_data=record_data,
                created_by_user_id=record.created_by_user_id,
            )

            calculated_hash = calculate_record_hash(
                integrity_payload
            )

            if not hmac.compare_digest(
                record.record_hash,
                calculated_hash
            ):
                raise ValueError(
                    "Clinical record integrity verification failed."
                )

            patient_records.append({
                "record_type": record.record_type,
                "recorded_at": (
                    record.recorded_at.isoformat()
                    if record.recorded_at else None
                ),
                "created_at": record.created_at.isoformat(),
                "record_data": record_data,
            })

    except (ValueError, RuntimeError, TypeError):
        from flask import current_app

        current_app.logger.exception(
            "Patient clinical record verification failed."
        )
        return jsonify({
            "error": "Clinical records are temporarily unavailable."
        }), 409

    return jsonify({
        "count": len(patient_records),
        "records": patient_records,
    }), 200

@records_bp.route("/<int:record_id>", methods=["GET"])
@roles_required("researcher", "admin")
def get_record(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    return jsonify({"record": record.to_dict()}), 200


@records_bp.route("/<int:record_id>/verify", methods=["GET"])
@roles_required("researcher", "admin")
def verify_record(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    try:
        record_data = decrypt_record_data(
            envelope=record.record_data,
            record_id=record.id,
            patient_id=record.patient_id,
            record_type=record.record_type,
        )
    except (ValueError, RuntimeError):
        return jsonify({
            "record_id": record.id,
            "integrity_status": "unavailable",
            "integrity_result": "FAIL",
            "message": "Clinical data authentication failed."
        }), 409

    integrity_payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=(
            record.recorded_at.astimezone(timezone.utc).isoformat()
            if record.recorded_at else None
        ),
        record_data=record_data,
        created_by_user_id=record.created_by_user_id
    )

    calculated_hash = calculate_record_hash(integrity_payload)

    is_valid = hmac.compare_digest(
        record.record_hash,
        calculated_hash
    )

    return jsonify({
        "record_id": record.id,
        "integrity_status": "valid" if is_valid else "tampered",
        "integrity_result": "PASS" if is_valid else "FAIL",
        "stored_hash": record.record_hash,
        "calculated_hash": calculated_hash
    }), 200

@records_bp.route("/<int:record_id>/blockchain", methods=["GET"])
@roles_required("researcher", "admin")
def get_record_blockchain(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    anchor = BlockchainAnchor.query.filter_by(
        clinical_record_id=record.id
    ).first()

    if not anchor:
        return jsonify({
            "record_id": record.id,
            "blockchain_status": "not_registered",
            "message": "No blockchain anchor exists for this record"
        }), 404

    response = {
        "record_id": record.id,
        "blockchain": anchor.to_dict()
    }

    if anchor.status == "anchored":
        try:
            response["fabric_record"] = get_blockchain_record(
                anchor.fabric_record_id
            )
        except Exception:
            response["fabric_record_error"] = (
                "Unable to retrieve record from Fabric"
            )

    return jsonify(response), 200


@records_bp.route(
    "/<int:record_id>/blockchain/verify",
    methods=["POST"]
)
@roles_required("researcher", "admin")
def verify_record_blockchain(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    anchor = BlockchainAnchor.query.filter_by(
        clinical_record_id=record.id
    ).first()

    if not anchor:
        return jsonify({
            "error": "Blockchain anchor not found"
        }), 404

    if anchor.status != "anchored":
        return jsonify({
            "record_id": record.id,
            "blockchain_status": anchor.status,
            "verification_status": "not_verified",
            "message": "Record does not have a confirmed Fabric anchor"
        }), 409

    try:
        record_data = decrypt_record_data(
            envelope=record.record_data,
            record_id=record.id,
            patient_id=record.patient_id,
            record_type=record.record_type,
        )
    except (ValueError, RuntimeError):
        return jsonify({
            "record_id": record.id,
            "integrity_status": "unavailable",
            "fabric_verification": "not_performed",
            "verification_status": "failed",
            "message": "Clinical data authentication failed."
        }), 409

    integrity_payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=(
            record.recorded_at.astimezone(timezone.utc).isoformat()
            if record.recorded_at else None
        ),
        record_data=record_data,
        created_by_user_id=record.created_by_user_id
    )

    calculated_hash = calculate_record_hash(integrity_payload)

    local_integrity_valid = hmac.compare_digest(
        record.record_hash,
        calculated_hash
    )

    anchor_hash_matches = hmac.compare_digest(
        anchor.record_hash,
        calculated_hash
    )

    try:
        fabric_result = verify_blockchain_record(
            anchor.fabric_record_id,
            calculated_hash
        )
    except Exception:
        return jsonify({
            "record_id": record.id,
            "integrity_status": (
                "valid" if local_integrity_valid else "tampered"
            ),
            "fabric_verification": "unavailable",
            "verification_status": "incomplete",
            "message": "Unable to complete Fabric verification"
        }), 502

    fabric_valid = fabric_result.get("valid") is True

    overall_valid = (
        local_integrity_valid
        and anchor_hash_matches
        and fabric_valid
    )

    return jsonify({
        "record_id": record.id,
        "fabric_record_id": anchor.fabric_record_id,
        "integrity_status": (
            "valid" if local_integrity_valid else "tampered"
        ),
        "anchor_hash_matches": anchor_hash_matches,
        "fabric_verification": (
            "valid" if fabric_valid else "invalid"
        ),
        "verification_status": (
            "verified" if overall_valid else "failed"
        ),
        "stored_database_hash": record.record_hash,
        "calculated_hash": calculated_hash,
        "fabric_stored_hash": fabric_result.get("storedHash"),
        "fabric_transaction_id": fabric_result.get("transactionId")
    }), 200


@records_bp.route(
    "/<int:record_id>/blockchain/retry",
    methods=["POST"]
)
@roles_required("researcher", "admin")
def retry_record_blockchain(record_id):
    record = db.session.get(ClinicalRecord, record_id)

    if not record:
        return jsonify({"error": "Clinical record not found"}), 404

    anchor = (
        BlockchainAnchor.query
        .filter_by(clinical_record_id=record.id)
        .with_for_update()
        .first()
    )

    if not anchor:
        return jsonify({
            "error": "Blockchain anchor not found"
        }), 404

    if anchor.status not in ("pending", "failed"):
        return jsonify({
            "error": "Blockchain retry is not allowed",
            "blockchain_status": anchor.status,
            "message": (
                "Only pending or failed anchors can be retried"
            )
        }), 409

    patient = db.session.get(Patient, record.patient_id)

    if not patient or not patient.is_active:
        return jsonify({
            "error": "Active patient not found"
        }), 404

    if (
        record.source != "synthetic"
        or patient.source != "synthetic"
    ):
        return jsonify({
            "error": "Only synthetic patient records can be anchored"
        }), 403

    if anchor.fabric_patient_id != patient.patient_code:
        return jsonify({
            "error": "Blockchain patient identifier mismatch"
        }), 409

    if anchor.fabric_record_id != f"VRAPG-REC-{record.id}":
        return jsonify({
            "error": "Blockchain record identifier mismatch"
        }), 409

    try:
        record_data = decrypt_record_data(
            envelope=record.record_data,
            record_id=record.id,
            patient_id=record.patient_id,
            record_type=record.record_type,
        )
    except (ValueError, RuntimeError):
        return jsonify({
            "record_id": record.id,
            "integrity_status": "unavailable",
            "blockchain_retry": "rejected",
            "message": "Clinical data authentication failed."
        }), 409

    integrity_payload = build_integrity_payload(
        patient_id=record.patient_id,
        record_type=record.record_type,
        source=record.source,
        source_reference=record.source_reference,
        recorded_at=(
            record.recorded_at.astimezone(timezone.utc).isoformat()
            if record.recorded_at else None
        ),
        record_data=record_data,
        created_by_user_id=record.created_by_user_id
    )

    calculated_hash = calculate_record_hash(integrity_payload)

    local_hash_valid = hmac.compare_digest(
        record.record_hash,
        calculated_hash
    )

    anchor_hash_valid = hmac.compare_digest(
        anchor.record_hash,
        calculated_hash
    )

    if not local_hash_valid or not anchor_hash_valid:
        return jsonify({
            "error": "Record integrity verification failed",
            "integrity_status": "tampered",
            "blockchain_retry": "rejected"
        }), 409

    # Claim the retry before making external network requests.
    anchor.status = "retrying"
    anchor.attempt_count += 1
    anchor.last_error = None

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Unable to claim blockchain retry"
        }), 500

    anchor_id = anchor.id

    try:
        register_patient(patient.patient_code)

        gateway_result = anchor_record(
            record_id=anchor.fabric_record_id,
            patient_id=patient.patient_code,
            record_hash=calculated_hash,
            record_type=record.record_type
        )

        if not isinstance(gateway_result, dict):
            raise RuntimeError(
                "Fabric Gateway returned an invalid response"
            )

        fabric_record = gateway_result.get("record")
        verification = gateway_result.get("verification")

        if (
            gateway_result.get("status") != "anchored"
            or not isinstance(fabric_record, dict)
            or not isinstance(verification, dict)
            or verification.get("valid") is not True
        ):
            raise RuntimeError(
                "Fabric anchoring confirmation was incomplete"
            )

        if (
            fabric_record.get("recordId") != anchor.fabric_record_id
            or fabric_record.get("patientId") != patient.patient_code
            or fabric_record.get("recordHash") != calculated_hash
            or fabric_record.get("recordType") != record.record_type
        ):
            raise RuntimeError(
                "Fabric record does not match the expected record"
            )

        anchor.status = "anchored"
        anchor.transaction_id = fabric_record.get("transactionId")

        created_at = fabric_record.get("createdAt")

        if created_at:
            try:
                anchor.anchored_at = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                )
            except (ValueError, TypeError, AttributeError):
                anchor.anchored_at = datetime.now(timezone.utc)
        else:
            anchor.anchored_at = datetime.now(timezone.utc)

        anchor.last_error = None
        db.session.commit()

    except Exception as error:
        current_app.logger.exception("Fabric anchoring retry failed")
        db.session.rollback()

        anchor = db.session.get(BlockchainAnchor, anchor_id)

        if anchor:
            anchor.status = "failed"
            anchor.last_error = str(error)[:1000]
            db.session.commit()

        return jsonify({
            "error": "Unable to complete Fabric anchoring",
            "message": (
                "The retry failed. You may inspect the blockchain "
                "status and retry again."
            )
        }), 502

    return jsonify({
        "message": "Blockchain anchoring completed successfully",
        "record_id": record.id,
        "blockchain": anchor.to_dict()
    }), 200
