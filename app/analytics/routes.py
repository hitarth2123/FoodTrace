"""
app/analytics/routes.py — Analytics Blueprint for FoodTrace.

Endpoint:
  GET /analytics/dashboard — aggregate counts for Farms, FoodBatches, Shipments.
  Restricted to system_admin and auditor roles.
"""

from datetime import date
from flask import Blueprint, request, jsonify
from sqlalchemy import func

from app import db
from app.models import Farm, FoodBatch, Shipment, VALID_STATUSES
from app.auth.decorators import roles_required

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/dashboard", methods=["GET"])
@roles_required("system_admin", "auditor")
def dashboard():
    """
    Return aggregated supply chain metrics.

    Optional query params:
        start_date (YYYY-MM-DD) — harvest_date range start (inclusive)
        end_date   (YYYY-MM-DD) — harvest_date range end   (inclusive)

    Returns 400 if dates are malformed or start_date > end_date.
    """
    # --- Date range validation -------------------------------------------
    start_date = None
    end_date = None

    raw_start = request.args.get("start_date")
    raw_end = request.args.get("end_date")

    if raw_start:
        try:
            start_date = date.fromisoformat(raw_start)
        except ValueError:
            return jsonify(
                error="bad_request",
                message=f"Invalid start_date '{raw_start}'. Use YYYY-MM-DD format.",
                status=400,
            ), 400

    if raw_end:
        try:
            end_date = date.fromisoformat(raw_end)
        except ValueError:
            return jsonify(
                error="bad_request",
                message=f"Invalid end_date '{raw_end}'. Use YYYY-MM-DD format.",
                status=400,
            ), 400

    if start_date and end_date and start_date > end_date:
        return jsonify(
            error="bad_request",
            message="start_date must not be later than end_date.",
            status=400,
        ), 400

    # --- Aggregate counts ------------------------------------------------
    total_farms = db.session.query(func.count(Farm.id)).scalar()
    total_batches = db.session.query(func.count(FoodBatch.id)).scalar()
    total_shipments = db.session.query(func.count(Shipment.id)).scalar()

    # Shipments grouped by status
    status_rows = (
        db.session.query(Shipment.status, func.count(Shipment.id))
        .group_by(Shipment.status)
        .all()
    )
    shipments_by_status = {s: 0 for s in VALID_STATUSES}
    for status, count in status_rows:
        shipments_by_status[status] = count

    # Batches in harvest date range
    batch_query = db.session.query(func.count(FoodBatch.id))
    if start_date:
        batch_query = batch_query.filter(FoodBatch.harvest_date >= start_date)
    if end_date:
        batch_query = batch_query.filter(FoodBatch.harvest_date <= end_date)
    batches_in_range = batch_query.scalar()

    return jsonify(
        total_farms=total_farms,
        total_batches=total_batches,
        total_shipments=total_shipments,
        shipments_by_status=shipments_by_status,
        batches_in_range=batches_in_range,
    ), 200
