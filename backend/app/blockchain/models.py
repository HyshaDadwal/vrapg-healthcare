from datetime import datetime, timezone

from app import db


class BlockchainAnchor(db.Model):
    __tablename__ = "blockchain_anchors"

    id = db.Column(db.Integer, primary_key=True)

    clinical_record_id = db.Column(
        db.Integer,
        db.ForeignKey("clinical_records.id"),
        nullable=False,
        unique=True,
        index=True
    )

    fabric_record_id = db.Column(
        db.String(128),
        nullable=False,
        unique=True
    )

    fabric_patient_id = db.Column(
        db.String(64),
        nullable=False,
        index=True
    )

    record_hash = db.Column(
        db.String(64),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    transaction_id = db.Column(
        db.String(128),
        nullable=True
    )

    anchored_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    attempt_count = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    last_error = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "clinical_record_id": self.clinical_record_id,
            "fabric_record_id": self.fabric_record_id,
            "fabric_patient_id": self.fabric_patient_id,
            "record_hash": self.record_hash,
            "status": self.status,
            "transaction_id": self.transaction_id,
            "anchored_at": (
                self.anchored_at.isoformat()
                if self.anchored_at else None
            ),
            "attempt_count": self.attempt_count,
            "last_error": self.last_error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }
