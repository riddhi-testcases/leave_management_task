from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from sqlalchemy import func
from ..extensions import db
from ..models import Employee

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    employee = Employee.query.filter(func.lower(Employee.email) == email).first()
    if not employee or not employee.is_active or not employee.check_password(password):
        from flask import current_app
        current_app.logger.warning("event=AUTH_FAILURE actor=unknown reason=invalid_credentials")
        return jsonify({"error": "Invalid email or password"}), 401

    token = create_access_token(
        identity=str(employee.id),
        additional_claims={"role": employee.role},
    )
    from flask import current_app
    current_app.logger.info("event=AUTH_LOGIN_SUCCESS actor_id=%s" % employee.id)
    return jsonify({"access_token": token, "user": employee.to_dict()}), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    employee = db.session.get(Employee, int(get_jwt_identity()))
    if not employee or not employee.is_active:
        return jsonify({"error": "Authenticated employee not found"}), 401
    return jsonify({"user": employee.to_dict()}), 200
