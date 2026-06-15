"""
app/__init__.py — Application Factory for FoodTrace Farm-to-Fork.

All Flask extensions are initialized here and registered against the app
instance created by create_app(). This pattern allows multiple app instances
(production, testing) with different configurations and prevents circular imports.
"""

import logging
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt

from config import config_map

# ---------------------------------------------------------------------------
# Extension singletons — bound to the app inside create_app()
# ---------------------------------------------------------------------------
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
bcrypt = Bcrypt()

logger = logging.getLogger(__name__)


def create_app(config_name: str = "development") -> Flask:
    """
    Application factory.

    :param config_name: One of 'development', 'testing', or 'production'.
                        Resolved via the APP_CONFIG env var when not supplied.
    :returns: Configured Flask application instance.
    """
    import os
    config_name = os.environ.get("APP_CONFIG", config_name)

    app = Flask(__name__)

    # ------------------------------------------------------------------
    # Load configuration
    # ------------------------------------------------------------------
    cfg_class = config_map.get(config_name)
    if cfg_class is None:
        raise ValueError(f"Unknown config name: '{config_name}'")
    app.config.from_object(cfg_class)

    # ------------------------------------------------------------------
    # Initialize extensions
    # ------------------------------------------------------------------
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)

    # ------------------------------------------------------------------
    # JWT token blocklist loader (logout support)
    # ------------------------------------------------------------------
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):  # noqa: ANN001
        from app.models import TokenBlocklist
        jti = jwt_payload["jti"]
        return TokenBlocklist.query.filter_by(jti=jti).first() is not None

    # ------------------------------------------------------------------
    # Register Blueprints
    # ------------------------------------------------------------------
    from app.auth.routes import auth_bp
    from app.operations.routes import operations_bp
    from app.analytics.routes import analytics_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(operations_bp, url_prefix="/operations")
    app.register_blueprint(analytics_bp, url_prefix="/analytics")

    # ------------------------------------------------------------------
    # CLI command: flask seed-roles (Requirements 2.1, 9.3)
    # ------------------------------------------------------------------
    @app.cli.command("seed-roles")
    def seed_roles():
        """Seed the four canonical Role records into the database."""
        from app.models import Role
        roles = [
            ("system_admin", "Full platform access"),
            ("farm_manager", "Manage farms and food batches"),
            ("logistics", "Manage shipments"),
            ("auditor", "Read-only access"),
        ]
        created = 0
        for name, description in roles:
            if not Role.query.filter_by(name=name).first():
                db.session.add(Role(name=name, description=description))
                created += 1
        db.session.commit()
        print(f"Seeded {created} role(s). ({len(roles) - created} already existed.)")

    # ------------------------------------------------------------------
    # Root route — serves the web UI
    # ------------------------------------------------------------------
    @app.route("/")
    def index():
        from flask import render_template
        return render_template("index.html")

    # ------------------------------------------------------------------
    # Global JSON error handlers (Requirements 9.4, 9.5)
    # ------------------------------------------------------------------
    @app.errorhandler(404)
    def not_found(e):  # noqa: ANN001
        return jsonify(error="not_found", message="The requested resource does not exist.", status=404), 404

    @app.errorhandler(500)
    def internal_error(e):  # noqa: ANN001
        logger.exception("Unhandled server error: %s", e)
        return jsonify(error="internal_error", message="An unexpected error occurred.", status=500), 500

    return app
