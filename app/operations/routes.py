"""
app/operations/routes.py — Operations Blueprint registration.

The actual route handlers are defined in farms.py, batches.py, and
shipments.py and imported below to register them against this blueprint.
"""

from flask import Blueprint

operations_bp = Blueprint("operations", __name__)

# Import route modules to register their handlers on operations_bp.
# These imports must come AFTER the blueprint is defined to avoid
# circular import issues.
from app.operations import farms, batches, shipments  # noqa: F401, E402
