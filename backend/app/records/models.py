
from datetime import datetime, timezone

from app import db


class ClinicalRecord(db.Model):
    __tablename__ = "clinical_records"

    id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.id"),
        nullable=False,
        index=True
    )

    record_type = db.Column(
        db.String(100),
        nullable=False
    )

    source = db.Column(
        db.String(50),
        nullable=False,
        default="synthetic"
    )

    source_reference = db.Column(
        db.String(255),
        nullable=True
    )

    recorded_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    record_data = db.Column(
        db.JSON,
        nullable=False
    )

    record_hash = db.Column(
        db.String(64),
        nullable=False
    )

    created_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "record_type": self.record_type,
            "source": self.source,
            "source_reference": self.source_reference,
            "recorded_at": (
                self.recorded_at.isoformat()
                if self.recorded_at else None
            ),
            "record_data": self.record_data,
            "record_hash": self.record_hash,
            "created_by_user_id": self.created_by_user_id,
            "created_at": self.created_at.isoformat()
        }
