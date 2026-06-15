"""
app/operations/batches.py — FoodBatch CRUD routes.
"""

from datetime import date
from flask import request, jsonify
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import Farm, FoodBatch
from app.auth.decorators import admin_required, roles_required
from flask_jwt_extended import jwt_required

from app.operations.routes import operations_bp


@operations_bp.route("/batches", methods=["GET"])
@jwt_required()
def list_batches():
    """Return all FoodBatches with farm_id and shipment IDs."""
    batches = FoodBatch.query.order_by(FoodBatch.id).all()
    return jsonify(batches=[b.to_dict() for b in batches]), 200


@operations_bp.route("/batches", methods=["POST"])
@roles_required("system_admin", "farm_manager")
def create_batch():
    """Create a new FoodBatch. All fields are required."""
    data = request.get_json(silent=True) or {}
    required = ["tracking_id", "harvest_date", "product_type", "quantity", "unit", "farm_id"]
    missing = [f for f in required if not data.get(f) and data.get(f) != 0]
    if missing:
        return jsonify(
            error="bad_request",
            message=f"Missing required fields: {', '.join(missing)}.",
            status=400,
        ), 400

    # Validate farm reference
    farm = db.session.get(Farm, data["farm_id"])
    if not farm:
        return jsonify(
            error="bad_request",
            message=f"Farm with id {data['farm_id']} does not exist.",
            status=400,
        ), 400

    # Parse harvest_date
    try:
        harvest_date = date.fromisoformat(str(data["harvest_date"]))
    except ValueError:
        return jsonify(
            error="bad_request",
            message="harvest_date must be a valid ISO 8601 date (YYYY-MM-DD).",
            status=400,
        ), 400

    batch = FoodBatch(
        tracking_id=str(data["tracking_id"]).strip(),
        harvest_date=harvest_date,
        product_type=str(data["product_type"]).strip(),
        quantity=float(data["quantity"]),
        unit=str(data["unit"]).strip(),
        farm_id=int(data["farm_id"]),
    )
    db.session.add(batch)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            error="conflict",
            message=f"A batch with tracking_id '{data['tracking_id']}' already exists.",
            status=409,
        ), 409

    return jsonify(batch.to_dict()), 201


@operations_bp.route("/batches/<int:batch_id>", methods=["GET"])
@jwt_required()
def get_batch(batch_id: int):
    """Return a single FoodBatch by ID."""
    batch = FoodBatch.query.get_or_404(batch_id)
    return jsonify(batch.to_dict()), 200


@operations_bp.route("/batches/<int:batch_id>", methods=["PUT"])
@roles_required("system_admin", "farm_manager")
def update_batch(batch_id: int):
    """Update allowed FoodBatch fields."""
    batch = FoodBatch.query.get_or_404(batch_id)
    data = request.get_json(silent=True) or {}

    if "product_type" in data:
        batch.product_type = str(data["product_type"]).strip()
    if "quantity" in data:
        batch.quantity = float(data["quantity"])
    if "unit" in data:
        batch.unit = str(data["unit"]).strip()
    if "harvest_date" in data:
        try:
            batch.harvest_date = date.fromisoformat(str(data["harvest_date"]))
        except ValueError:
            return jsonify(
                error="bad_request",
                message="harvest_date must be a valid ISO 8601 date.",
                status=400,
            ), 400

    db.session.commit()
    return jsonify(batch.to_dict()), 200


@operations_bp.route("/batches/<int:batch_id>", methods=["DELETE"])
@admin_required
def delete_batch(batch_id: int):
    """Delete a FoodBatch. Blocked if dependent Shipments exist."""
    batch = FoodBatch.query.get_or_404(batch_id)
    if batch.shipments.count() > 0:
        return jsonify(
            error="conflict",
            message="Cannot delete batch with existing shipments.",
            status=409,
        ), 409

    db.session.delete(batch)
    db.session.commit()
    return "", 204
