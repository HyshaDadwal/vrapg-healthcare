import base64
import json
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


ALGORITHM = "AES-256-GCM"
ENVELOPE_VERSION = 1
NONCE_LENGTH = 12


def _reject_json_constant(value):
    raise ValueError(f"Non-standard JSON constant: {value}")


def _load_encryption_key():
    encoded_key = os.getenv("CLINICAL_DATA_ENCRYPTION_KEY")

    if not encoded_key:
        raise RuntimeError(
            "Clinical data encryption key is not configured."
        )

    try:
        key = base64.b64decode(encoded_key, validate=True)
    except Exception as exc:
        raise RuntimeError(
            "Clinical data encryption key is not valid Base64."
        ) from exc

    if len(key) != 32:
        raise RuntimeError(
            "Clinical data encryption key must decode to 32 bytes."
        )

    return key


def _build_aad(record_id, patient_id, record_type):
    context = {
        "record_id": record_id,
        "patient_id": patient_id,
        "record_type": record_type,
        "version": ENVELOPE_VERSION,
    }

    return json.dumps(
        context,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def encrypt_record_data(record_data, record_id, patient_id, record_type):
    if not isinstance(record_data, dict) or not record_data:
        raise ValueError("Clinical record data must be a non-empty object.")

    if (
        isinstance(record_id, bool)
        or not isinstance(record_id, int)
        or record_id <= 0
    ):
        raise ValueError("A valid record ID is required for encryption.")

    if (
        isinstance(patient_id, bool)
        or not isinstance(patient_id, int)
        or patient_id <= 0
    ):
        raise ValueError("A valid patient ID is required for encryption.")

    if not isinstance(record_type, str) or not record_type:
        raise ValueError("A valid record type is required for encryption.")

    try:
        plaintext = json.dumps(
            record_data,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Clinical data must contain valid JSON values.") from exc

    nonce = secrets.token_bytes(NONCE_LENGTH)
    aad = _build_aad(record_id, patient_id, record_type)

    ciphertext = AESGCM(_load_encryption_key()).encrypt(
        nonce,
        plaintext,
        aad,
    )

    return {
        "version": ENVELOPE_VERSION,
        "algorithm": ALGORITHM,
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }


def decrypt_record_data(envelope, record_id, patient_id, record_type):
    if not isinstance(envelope, dict):
        raise ValueError("Clinical record is not an encrypted envelope.")

    if (
        type(envelope.get("version")) is not int
        or envelope.get("version") != ENVELOPE_VERSION
        or envelope.get("algorithm") != ALGORITHM
    ):
        raise ValueError("Unsupported clinical data encryption format.")

    if set(envelope.keys()) != {
        "version",
        "algorithm",
        "nonce",
        "ciphertext",
    }:
        raise ValueError("Invalid clinical data encryption envelope.")

    try:
        nonce = base64.b64decode(envelope["nonce"], validate=True)
        ciphertext = base64.b64decode(
            envelope["ciphertext"],
            validate=True,
        )
    except Exception as exc:
        raise ValueError("Invalid encrypted clinical data encoding.") from exc

    if len(nonce) != NONCE_LENGTH:
        raise ValueError("Invalid AES-GCM nonce length.")

    aad = _build_aad(record_id, patient_id, record_type)

    try:
        plaintext = AESGCM(_load_encryption_key()).decrypt(
            nonce,
            ciphertext,
            aad,
        )
    except InvalidTag as exc:
        raise ValueError(
            "Clinical data authentication failed."
        ) from exc

    try:
        record_data = json.loads(
            plaintext.decode("utf-8"),
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(
            "Decrypted clinical data is not valid JSON."
        ) from exc

    if not isinstance(record_data, dict) or not record_data:
        raise ValueError("Decrypted clinical data has an invalid structure.")

    return record_data
