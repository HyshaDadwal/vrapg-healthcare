from datetime import datetime, timezone

from app import db


class PredictionAudit(db.Model):
    __tablename__ = "prediction_audits"

    id = db.Column(db.Integer, primary_key=True)

    requester_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    requested_record_id = db.Column(
        db.Integer,
        nullable=False,
        index=True
    )

    patient_id = db.Column(
        db.Integer,
        nullable=True
    )

    requested_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True
    )

    http_status = db.Column(
        db.Integer,
        nullable=False
    )

    governance_result = db.Column(
        db.String(20),
        nullable=True
    )

    clinical_result = db.Column(
        db.String(20),
        nullable=True
    )

    admission_decision = db.Column(
        db.String(20),
        nullable=True
    )

    admission_checks = db.Column(
        db.JSON,
        nullable=True
    )

    prediction_executed = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    model_name = db.Column(
        db.String(100),
        nullable=True
    )

    estimated_probability = db.Column(
        db.Float,
        nullable=True
    )

    confidence = db.Column(
        db.Float,
        nullable=True
    )

    prediction_decision = db.Column(
        db.String(20),
        nullable=True
    )

    predicted_class = db.Column(
        db.Integer,
        nullable=True
    )

    failure_reason = db.Column(
        db.Text,
        nullable=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "requester_user_id": self.requester_user_id,
            "requested_record_id": self.requested_record_id,
            "patient_id": self.patient_id,
            "requested_at": self.requested_at.isoformat(),
            "http_status": self.http_status,
            "governance_result": self.governance_result,
            "clinical_result": self.clinical_result,
            "admission_decision": self.admission_decision,
            "admission_checks": self.admission_checks,
            "prediction_executed": self.prediction_executed,
            "model_name": self.model_name,
            "estimated_probability": self.estimated_probability,
            "confidence": self.confidence,
            "prediction_decision": self.prediction_decision,
            "predicted_class": self.predicted_class,
            "failure_reason": self.failure_reason
        }
