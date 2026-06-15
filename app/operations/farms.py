"""
app/operations/farms.py — Farm CRUD routes.

All write operations require Farm Manager or System Admin role.
DELETE requires System Admin. Blocked if dependent FoodBatches exist.
"""

from flask import request, jsonify
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import Farm
from app.auth.decorators import admin_required, roles_required
from flask_jwt_extended import jwt_required

from app.operations.routes import operations_bp


@operations_bp.route("/farms", methods=["GET"])
@jwt_required()
def list_farms():
    """Return all farms with associated batch IDs."""
    farms = Farm.query.order_by(Farm.id).all()
    return jsonify(farms=[f.to_dict() for f in farms]), 200


@operations_bp.route("/farms", methods=["POST"])
@roles_required("system_admin", "farm_manager")
def create_farm():
    """Create a new Farm record. Requires name, location, owner_contact."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    location = (data.get("location") or "").strip()
    owner_contact = (data.get("owner_contact") or "").strip()

    if not name or not location or not owner_contact:
        return jsonify(
            error="bad_request",
            message="name, location, and owner_contact are required.",
            status=400,
        ), 400

    farm = Farm(name=name, location=location, owner_contact=owner_contact)
    db.session.add(farm)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            error="conflict",
            message=f"A farm with name '{name}' already exists.",
            status=409,
        ), 409

    return jsonify(farm.to_dict()), 201


@operations_bp.route("/farms/<int:farm_id>", methods=["GET"])
@jwt_required()
def get_farm(farm_id: int):
    """Return a single Farm by ID including batch IDs."""
    farm = Farm.query.get_or_404(farm_id)
    return jsonify(farm.to_dict()), 200


@operations_bp.route("/farms/<int:farm_id>", methods=["PUT"])
@roles_required("system_admin", "farm_manager")
def update_farm(farm_id: int):
    """Update allowed Farm fields."""
    farm = Farm.query.get_or_404(farm_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        farm.name = (data["name"] or "").strip()
    if "location" in data:
        farm.location = (data["location"] or "").strip()
    if "owner_contact" in data:
        farm.owner_contact = (data["owner_contact"] or "").strip()

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            error="conflict",
            message=f"A farm with name '{farm.name}' already exists.",
            status=409,
        ), 409

    return jsonify(farm.to_dict()), 200


@operations_bp.route("/farms/<int:farm_id>", methods=["DELETE"])
@admin_required
def delete_farm(farm_id: int):
    """Delete a Farm. Blocked if dependent FoodBatches exist."""
    farm = Farm.query.get_or_404(farm_id)
    if farm.batches.count() > 0:
        return jsonify(
            error="conflict",
            message="Cannot delete farm with existing food batches.",
            status=409,
        ), 409

    db.session.delete(farm)
    db.session.commit()
    return "", 204
