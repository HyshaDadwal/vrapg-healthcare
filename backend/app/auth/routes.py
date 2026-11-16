from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
    get_jwt
)

from app import db, bcrypt
from app.auth.models import User
from app.auth.decorators import roles_required

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
def register():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "error": "Email and password are required"
        }), 400

    if "@" not in email or len(email) > 255:
        return jsonify({
            "error": "Invalid email address"
        }), 400

    if len(password) < 12:
        return jsonify({
            "error": "Password must contain at least 12 characters"
        }), 400

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        return jsonify({
            "error": "An account with this email already exists"
        }), 409

    password_hash = bcrypt.generate_password_hash(
        password
    ).decode("utf-8")

    user = User(
        email=email,
        password_hash=password_hash,
        role="researcher"
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "message": "User registered successfully",
        "user": user.to_dict()
    }), 201


@auth_bp.post("/login")
def login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "error": "Email and password are required"
        }), 400

    user = User.query.filter_by(email=email).first()

    if (
        not user
        or not user.is_active
        or not bcrypt.check_password_hash(
            user.password_hash, password
        )
    ):
        return jsonify({
            "error": "Invalid email or password"
        }), 401

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "role": user.role
        }
    )

    return jsonify({
        "message": "Login successful",
        "access_token": access_token,
        "user": user.to_dict()
    }), 200


@auth_bp.get("/me")
@jwt_required()
def get_current_user():

    user_id = get_jwt_identity()
    claims = get_jwt()

    user = db.session.get(User, int(user_id))

    if not user or not user.is_active:
        return jsonify({
            "error": "User account is unavailable"
        }), 401

    return jsonify({
        "user": user.to_dict(),
        "token_role": claims.get("role")
    }), 200

@auth_bp.get("/researcher-area")
@roles_required("researcher")
def researcher_area():

    return jsonify({
        "message": "Researcher access granted",
        "role": "researcher"
    }), 200


@auth_bp.get("/admin-area")
@roles_required("admin")
def admin_area():

    return jsonify({
        "message": "Administrator access granted",
        "role": "admin"
    }), 200
