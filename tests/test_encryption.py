import base64

import pytest

from app.records.encryption import (
    decrypt_record_data,
    encrypt_record_data,
)


RECORD_DATA = {
    "Glucose": 120,
    "BMI": 28.5,
}

RECORD_CONTEXT = {
    "record_id": 10,
    "patient_id": 5,
    "record_type": "diabetes_prediction",
}


def test_encryption_round_trip():
    envelope = encrypt_record_data(
        RECORD_DATA,
        **RECORD_CONTEXT,
    )

    decrypted = decrypt_record_data(
        envelope,
        **RECORD_CONTEXT,
    )

    assert decrypted == RECORD_DATA
    assert envelope["algorithm"] == "AES-256-GCM"
    assert envelope["version"] == 1
    assert "Glucose" not in str(envelope)


def test_repeated_encryption_uses_unique_nonce():
    first = encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)
    second = encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)

    assert first["nonce"] != second["nonce"]
    assert first["ciphertext"] != second["ciphertext"]


@pytest.mark.parametrize(
    "context_change",
    [
        {"record_id": 11},
        {"patient_id": 6},
        {"record_type": "other_record_type"},
    ],
)
def test_decryption_rejects_modified_record_context(context_change):
    envelope = encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)
    changed_context = {**RECORD_CONTEXT, **context_change}

    with pytest.raises(ValueError, match="authentication failed"):
        decrypt_record_data(envelope, **changed_context)


def test_decryption_rejects_modified_ciphertext():
    envelope = encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)
    modified = dict(envelope)

    ciphertext = modified["ciphertext"]
    modified["ciphertext"] = (
        ("A" if ciphertext[0] != "A" else "B") + ciphertext[1:]
    )

    with pytest.raises(ValueError, match="authentication failed"):
        decrypt_record_data(modified, **RECORD_CONTEXT)


@pytest.mark.parametrize(
    "envelope",
    [
        None,
        {},
        {"version": 2, "algorithm": "AES-256-GCM"},
        {
            "version": 1,
            "algorithm": "AES-256-GCM",
            "nonce": "invalid!",
            "ciphertext": "invalid!",
        },
        {
            "version": 1,
            "algorithm": "AES-256-GCM",
            "nonce": base64.b64encode(b"short").decode("ascii"),
            "ciphertext": base64.b64encode(b"ciphertext").decode("ascii"),
        },
        {
            "version": 1,
            "algorithm": "AES-256-GCM",
            "nonce": base64.b64encode(b"123456789012").decode("ascii"),
            "ciphertext": base64.b64encode(b"ciphertext").decode("ascii"),
            "unexpected": "field",
        },
    ],
)
def test_decryption_rejects_malformed_envelopes(envelope):
    with pytest.raises(ValueError):
        decrypt_record_data(envelope, **RECORD_CONTEXT)


@pytest.mark.parametrize(
    "key_value",
    [
        None,
        "not-valid-base64!",
        base64.b64encode(b"too-short").decode("ascii"),
    ],
)
def test_encryption_rejects_invalid_key_configuration(
    monkeypatch,
    key_value,
):
    if key_value is None:
        monkeypatch.delenv(
            "CLINICAL_DATA_ENCRYPTION_KEY",
            raising=False,
        )
    else:
        monkeypatch.setenv(
            "CLINICAL_DATA_ENCRYPTION_KEY",
            key_value,
        )

    with pytest.raises(RuntimeError):
        encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)


@pytest.mark.parametrize(
    "record_data",
    [
        None,
        {},
        [],
        {"value": float("nan")},
        {"value": object()},
    ],
)
def test_encryption_rejects_invalid_clinical_data(record_data):
    with pytest.raises(ValueError):
        encrypt_record_data(record_data, **RECORD_CONTEXT)


def test_encryption_rejects_invalid_record_identifiers():
    with pytest.raises(ValueError):
        encrypt_record_data(
            RECORD_DATA,
            record_id=0,
            patient_id=5,
            record_type="diabetes_prediction",
        )

    with pytest.raises(ValueError):
        encrypt_record_data(
            RECORD_DATA,
            record_id=10,
            patient_id=-1,
            record_type="diabetes_prediction",
        )


@pytest.mark.parametrize(
    "plaintext",
    [
        b"[]",
        b'"clinical data"',
        b"null",
        b"{}",
    ],
)
def test_decryption_rejects_authenticated_invalid_json_structures(app, plaintext):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    from app.records.encryption import (
        ALGORITHM,
        ENVELOPE_VERSION,
        _build_aad,
    )

    nonce = bytes(range(12))
    key = bytes(range(32))

    ciphertext = AESGCM(key).encrypt(
        nonce,
        plaintext,
        _build_aad(**RECORD_CONTEXT),
    )

    envelope = {
        "version": ENVELOPE_VERSION,
        "algorithm": ALGORITHM,
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }

    with pytest.raises(ValueError, match="invalid structure"):
        decrypt_record_data(envelope, **RECORD_CONTEXT)


@pytest.mark.parametrize(
    "context_change",
    [
        {"record_id": True},
        {"patient_id": True},
        {"record_id": False},
        {"patient_id": False},
    ],
)
def test_encryption_rejects_boolean_record_identifiers(context_change):
    context = {**RECORD_CONTEXT, **context_change}

    with pytest.raises(ValueError):
        encrypt_record_data(RECORD_DATA, **context)


@pytest.mark.parametrize(
    "plaintext",
    [
        b'{"value":NaN}',
        b'{"value":Infinity}',
        b'{"value":-Infinity}',
    ],
)
def test_decryption_rejects_nonstandard_json_constants(app, plaintext):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    from app.records.encryption import (
        ALGORITHM,
        ENVELOPE_VERSION,
        _build_aad,
    )

    nonce = bytes(range(12))
    key = bytes(range(32))

    ciphertext = AESGCM(key).encrypt(
        nonce,
        plaintext,
        _build_aad(**RECORD_CONTEXT),
    )

    envelope = {
        "version": ENVELOPE_VERSION,
        "algorithm": ALGORITHM,
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }

    with pytest.raises(ValueError):
        decrypt_record_data(envelope, **RECORD_CONTEXT)


@pytest.mark.parametrize("invalid_version", [True, 1.0, "1"])
def test_decryption_rejects_non_integer_envelope_version(invalid_version):
    envelope = encrypt_record_data(RECORD_DATA, **RECORD_CONTEXT)
    envelope["version"] = invalid_version

    with pytest.raises(ValueError):
        decrypt_record_data(envelope, **RECORD_CONTEXT)
