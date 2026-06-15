"""
app/operations/shipments.py — Shipment CRUD routes.
"""

from datetime import datetime
from flask import request, jsonify
from app import db
from app.models import FoodBatch, Shipment, VALID_STATUSES
from app.auth.decorators import admin_required, roles_required
from flask_jwt_extended import jwt_required

from app.operations.routes import operations_bp


def _parse_datetime(value: str) -> datetime:
    """Parse an ISO 8601 datetime string. Raises ValueError on invalid input."""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise ValueError(f"Invalid datetime value: '{value}'. Use ISO 8601 format (e.g. 2024-06-01T08:00:00).")


@operations_bp.route("/shipments", methods=["GET"])
@jwt_required()
def list_shipments():
    """Return all Shipments including temperature_log."""
    shipments = Shipment.query.order_by(Shipment.id).all()
    return jsonify(shipments=[s.to_dict() for s in shipments]), 200


@operations_bp.route("/shipments", methods=["POST"])
@roles_required("system_admin", "logistics")
def create_shipment():
    """Create a new Shipment. carrier, origin, destination, departure, food_batch_id required."""
    data = request.get_json(silent=True) or {}
    required = ["carrier", "origin", "destination", "departure", "food_batch_id"]
    missing = [f for f in required if not data.get(f) and data.get(f) != 0]
    if missing:
        return jsonify(
            error="bad_request",
            message=f"Missing required fields: {', '.join(missing)}.",
            status=400,
        ), 400

    batch = db.session.get(FoodBatch, data["food_batch_id"])
    if not batch:
        return jsonify(
            error="bad_request",
            message=f"FoodBatch with id {data['food_batch_id']} does not exist.",
            status=400,
        ), 400

    try:
        shipment = Shipment(
            carrier=str(data["carrier"]).strip(),
            origin=str(data["origin"]).strip(),
            destination=str(data["destination"]).strip(),
            departure=_parse_datetime(data["departure"]),
            food_batch_id=int(data["food_batch_id"]),
            status="pending",
            temperature_log=[],
        )
    except ValueError as e:
        return jsonify(error="bad_request", message=str(e), status=400), 400
    db.session.add(shipment)
    db.session.commit()
    return jsonify(shipment.to_dict()), 201


@operations_bp.route("/shipments/<int:shipment_id>", methods=["GET"])
@jwt_required()
def get_shipment(shipment_id: int):
    """Return a single Shipment by ID including full temperature_log."""
    shipment = Shipment.query.get_or_404(shipment_id)
    return jsonify(shipment.to_dict()), 200


@operations_bp.route("/shipments/<int:shipment_id>", methods=["PUT"])
@roles_required("system_admin", "logistics")
def update_shipment(shipment_id: int):
    """Update Shipment fields. Validates status against VALID_STATUSES."""
    shipment = Shipment.query.get_or_404(shipment_id)
    data = request.get_json(silent=True) or {}

    if "status" in data:
        if data["status"] not in VALID_STATUSES:
            return jsonify(
                error="bad_request",
                message=f"Invalid status '{data['status']}'. "
                        f"Must be one of: {', '.join(sorted(VALID_STATUSES))}.",
                status=400,
            ), 400
        shipment.status = data["status"]

    if "carrier" in data:
        shipment.carrier = str(data["carrier"]).strip()
    if "origin" in data:
        shipment.origin = str(data["origin"]).strip()
    if "destination" in data:
        shipment.destination = str(data["destination"]).strip()
    if "departure" in data:
        try:
            shipment.departure = _parse_datetime(data["departure"])
        except ValueError as e:
            return jsonify(error="bad_request", message=str(e), status=400), 400
    if "arrival" in data:
        try:
            shipment.arrival = _parse_datetime(data["arrival"]) if data["arrival"] else None
        except ValueError as e:
            return jsonify(error="bad_request", message=str(e), status=400), 400
    if "temperature_log" in data:
        # Merge new entries into existing log
        existing = shipment.temperature_log or []
        shipment.temperature_log = existing + list(data["temperature_log"])

    db.session.commit()
    return jsonify(shipment.to_dict()), 200


@operations_bp.route("/shipments/<int:shipment_id>", methods=["DELETE"])
@admin_required
def delete_shipment(shipment_id: int):
    """Delete a Shipment record."""
    shipment = Shipment.query.get_or_404(shipment_id)
    db.session.delete(shipment)
    db.session.commit()
    return "", 204
