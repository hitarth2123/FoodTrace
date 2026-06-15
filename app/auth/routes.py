"""
app/auth/routes.py — Authentication Blueprint for FoodTrace.

Endpoints:
  POST /auth/login    — validate credentials, return JWT access + refresh tokens
  POST /auth/logout   — add token JTI to blocklist (invalidate)
  POST /auth/refresh  — issue a new access token from a valid refresh token
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt,
    get_jwt_identity,
)
from app import db
from app.models import User, TokenBlocklist

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["POST"])
def login():
    """
    Authenticate a user and return JWT tokens.

    Request body (JSON):
        { "username": "...", "password": "..." }

    Returns 200 with access_token + refresh_token on success.
    Returns 401 on invalid credentials.
    """
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify(
            error="bad_request",
            message="username and password are required.",
            status=400,
        ), 400

    user = User.query.filter_by(username=username).first()
    if not user or not user.is_active or not user.check_password(password):
        return jsonify(
            error="unauthorized",
            message="Invalid username or password.",
            status=401,
        ), 401

    additional_claims = {"role": user.role.name}
    access_token = create_access_token(
        identity=str(user.id), additional_claims=additional_claims
    )
    refresh_token = create_refresh_token(
        identity=str(user.id), additional_claims=additional_claims
    )

    return jsonify(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        role=user.role.name,
    ), 200


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    """
    Invalidate the current access token by adding its JTI to the blocklist.

    Returns 200 on success.
    """
    jti = get_jwt()["jti"]
    blocked = TokenBlocklist(jti=jti)
    db.session.add(blocked)
    db.session.commit()
    return jsonify(message="Successfully logged out."), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """
    Issue a new access token using a valid refresh token.

    Returns 200 with a new access_token.
    """
    identity = get_jwt_identity()
    claims = get_jwt()
    new_token = create_access_token(
        identity=identity,
        additional_claims={"role": claims.get("role")},
    )
    return jsonify(access_token=new_token), 200
