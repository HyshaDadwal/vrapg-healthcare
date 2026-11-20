import os
import click

from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from dotenv import load_dotenv

load_dotenv()

db = SQLAlchemy()
bcrypt = Bcrypt()
jwt = JWTManager()
migrate = Migrate()


def create_app():
    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
    app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = 1800

    if not all([
        app.config["SECRET_KEY"],
        app.config["JWT_SECRET_KEY"],
        app.config["SQLALCHEMY_DATABASE_URI"]
    ]):
        raise RuntimeError("Required environment configuration is missing.")

    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)

    from app.auth.models import User
    from app.auth.routes import auth_bp
    from app.patients.models import Patient
    from app.patients.routes import patients_bp
    from app.consents.models import Consent
    from app.consents.routes import consents_bp
    from app.records.models import ClinicalRecord
    from app.records.routes import records_bp
    from app.admission.routes import admission_bp
    from app.predictions.routes import predictions_bp
    from app.predictions.models import PredictionAudit
    from app.blockchain.models import BlockchainAnchor

    @app.cli.command("create-patient-account")
    @click.option("--patient-id", required=True, type=int)
    @click.option("--email", required=True)
    def create_patient_account(patient_id, email):
        """Create and link a patient login account."""

        from sqlalchemy import select

        email = email.strip().lower()

        patient = db.session.get(Patient, patient_id)

        if not patient:
            click.echo("Error: Patient record not found.")
            return

        if patient.user_id is not None:
            click.echo("Error: This patient already has an account.")
            return

        if patient.source != "synthetic":
            click.echo(
                "Error: Clinical accounts require an authorized "
                "clinical provisioning workflow."
            )
            return

        existing_user = db.session.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()

        if existing_user:
            click.echo("Error: This email is already registered.")
            return

        password = click.prompt(
            "Enter patient password",
            hide_input=True,
            confirmation_prompt=True
        )

        if len(password) < 12:
            click.echo("Error: Password must contain at least 12 characters.")
            return

        password_hash = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        try:
            patient_user = User(
                email=email,
                password_hash=password_hash,
                role="patient"
            )

            db.session.add(patient_user)
            db.session.flush()

            patient.user_id = patient_user.id

            db.session.commit()

            click.echo("Patient account created and linked successfully.")
            click.echo(f"Patient ID: {patient.id}")
            click.echo(f"User ID: {patient_user.id}")

        except Exception:
            db.session.rollback()
            app.logger.exception("Patient account provisioning failed")
            click.echo("Error: Patient account creation failed.")

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(patients_bp, url_prefix="/api/patients")
    app.register_blueprint(consents_bp, url_prefix="/api/consents")
    app.register_blueprint(records_bp, url_prefix="/api/records")
    app.register_blueprint(admission_bp, url_prefix="/api/admission")
    app.register_blueprint(
        predictions_bp,
        url_prefix="/api/predictions"
    )

    @app.get("/api/health")
    def health():
        return jsonify({
            "status": "success",
            "message": "VRAPG Healthcare Backend is running"
        }), 200

    @app.get("/api/health/database")
    def database_health():
        from sqlalchemy import text

        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({
                "status": "success",
                "database": "connected"
            }), 200
        except Exception:
            app.logger.exception("Database connection failed")
            return jsonify({
                "status": "error",
                "database": "disconnected"
            }), 503

    return app
