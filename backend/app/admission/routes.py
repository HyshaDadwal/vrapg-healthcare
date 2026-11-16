
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity

from app.auth.decorators import roles_required
from app.admission.service import evaluate_record_admission


admission_bp = Blueprint("admission", __name__)


@admission_bp.post("/records/<int:record_id>")
@roles_required("researcher", "admin")
def evaluate_admission(record_id):
    requester_id = int(get_jwt_identity())

    result, status_code = evaluate_record_admission(
        record_id=record_id,
        requester_id=requester_id,
    )

    return jsonify(result), status_code
