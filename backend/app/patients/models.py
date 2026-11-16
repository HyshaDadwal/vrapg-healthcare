
from datetime import datetime, timezone
from app import db


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)

    # Pseudonymous identifier; do not store patient names here.
    patient_code = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True
    )

    # synthetic = research/test record
    # clinical = real clinical record
    source = db.Column(
        db.String(20),
        nullable=False,
        default="synthetic"
    )

    created_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "patient_code": self.patient_code,
            "source": self.source,
            "created_by_user_id": self.created_by_user_id,
            "has_patient_account": self.user_id is not None,
            "created_at": self.created_at.isoformat(),
            "is_active": self.is_active
        }
