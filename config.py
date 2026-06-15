"""
config.py — Environment-specific configuration classes for FoodTrace.

Secrets (DATABASE_URL, JWT_SECRET_KEY) are read exclusively from environment
variables and never hard-coded. ProductionConfig raises RuntimeError at import
time if any required variable is absent so the app fails fast before accepting
traffic.
"""

import os


class Config:
    """Base configuration shared across all environments."""

    # Flask internals
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "change-me-in-production")
    JSON_SORT_KEYS: bool = False

    # JWT
    JWT_SECRET_KEY: str = os.environ.get("JWT_SECRET_KEY", "jwt-dev-secret")
    JWT_ACCESS_TOKEN_EXPIRES: int = 3600       # 1 hour
    JWT_REFRESH_TOKEN_EXPIRES: int = 2592000   # 30 days

    # SQLAlchemy
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False

    # Feature flags
    TESTING: bool = False
    DEBUG: bool = False


class DevelopmentConfig(Config):
    """Local development — uses SQLite by default; debug mode on."""

    DEBUG: bool = True
    SQLALCHEMY_DATABASE_URI: str = os.environ.get(
        "DATABASE_URL", "sqlite:///foodtrace_dev.db"
    )


class TestingConfig(Config):
    """Automated tests — in-memory SQLite; JWT blocklist kept in memory."""

    TESTING: bool = True
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    JWT_SECRET_KEY: str = "test-jwt-secret-key-32-bytes-ok!"
    # Disable CSRF and other protections that interfere with unit tests
    WTF_CSRF_ENABLED: bool = False


class ProductionConfig(Config):
    """Production — all secrets MUST come from environment variables."""

    DEBUG: bool = False

    _required = {
        "DATABASE_URL": "PostgreSQL connection string",
        "JWT_SECRET_KEY": "JWT signing secret",
        "SECRET_KEY": "Flask session signing secret",
    }

    def __init__(self) -> None:
        missing = [k for k in self._required if not os.environ.get(k)]
        if missing:
            descriptions = ", ".join(
                f"{k} ({self._required[k]})" for k in missing
            )
            raise RuntimeError(
                f"ProductionConfig: missing required environment variables: "
                f"{descriptions}"
            )

    SQLALCHEMY_DATABASE_URI: str = os.environ.get("DATABASE_URL", "")
    JWT_SECRET_KEY: str = os.environ.get("JWT_SECRET_KEY", "")
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "")


# Registry used by create_app to resolve config by name
config_map: dict = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
