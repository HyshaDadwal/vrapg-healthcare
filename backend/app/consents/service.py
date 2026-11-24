from datetime import datetime, timezone

from app.consents.models import Consent


def evaluate_consent(patient_id, researcher_id, purpose):
    """
    Return the latest consent for the requested scope and its validity status.

    Possible statuses:
    valid, revoked, inactive, not_yet_effective, expired, not_found
    """
    consent = (
        Consent.query
        .filter_by(
            patient_id=patient_id,
            grantee_user_id=researcher_id,
            purpose=purpose,
        )
        .order_by(Consent.granted_at.desc(), Consent.id.desc())
        .first()
    )

    if consent is None:
        return None, "not_found"

    if consent.status == "revoked" or consent.revoked_at is not None:
        return consent, "revoked"

    if consent.status != "active":
        return consent, "inactive"

    now = datetime.now(timezone.utc)

    granted_at = consent.granted_at
    if granted_at.tzinfo is None:
        granted_at = granted_at.replace(tzinfo=timezone.utc)
    else:
        granted_at = granted_at.astimezone(timezone.utc)

    if granted_at > now:
        return consent, "not_yet_effective"

    expires_at = consent.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    else:
        expires_at = expires_at.astimezone(timezone.utc)

    if expires_at <= now:
        return consent, "expired"

    return consent, "valid"
