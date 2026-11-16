
import hashlib
import json


def calculate_record_hash(record_data):
    """
    Generate a deterministic SHA-256 hash
    for a clinical record.
    """

    canonical_data = json.dumps(
        record_data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )

    return hashlib.sha256(
        canonical_data.encode("utf-8")
    ).hexdigest()


def build_integrity_payload(
    patient_id,
    record_type,
    source,
    source_reference,
    recorded_at,
    record_data,
    created_by_user_id
):
    """
    Include both clinical content and provenance
    metadata in the integrity calculation.
    """

    return {
        "patient_id": patient_id,
        "record_type": record_type,
        "source": source,
        "source_reference": source_reference,
        "recorded_at": recorded_at,
        "record_data": record_data,
        "created_by_user_id": created_by_user_id
    }
