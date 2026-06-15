"""
tests/conftest.py — pytest fixtures for FoodTrace test suite.

Provides:
    app        — Flask app configured with TestingConfig + in-memory SQLite
    client     — Flask test client
    db_session — database session (schema created/torn down per session)
    admin_user, farm_manager_user, logistics_user, auditor_user — user fixtures
    admin_token, farm_manager_token, logistics_token, auditor_token — JWT fixtures
"""

import pytest
from app import create_app, db as _db
from app.models import Role, User


@pytest.fixture(scope="session")
def app():
    """Create a test Flask app with in-memory SQLite."""
    _app = create_app("testing")
    with _app.app_context():
        _db.create_all()
        _seed_roles()
        yield _app
        _db.drop_all()


def _seed_roles():
    """Insert the four canonical roles if not already present."""
    role_names = [
        ("system_admin", "Full platform access"),
        ("farm_manager", "Manage farms and food batches"),
        ("logistics", "Manage shipments"),
        ("auditor", "Read-only access"),
    ]
    for name, desc in role_names:
        if not Role.query.filter_by(name=name).first():
            _db.session.add(Role(name=name, description=desc))
    _db.session.commit()


@pytest.fixture(scope="session")
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture(scope="session")
def db_session(app):
    """Expose the db session for direct model access in tests."""
    with app.app_context():
        yield _db.session


def _make_user(username: str, email: str, password: str, role_name: str) -> User:
    """Helper to create and persist a User with the given role."""
    role = Role.query.filter_by(name=role_name).first()
    user = User(username=username, email=email, role_id=role.id)
    user.set_password(password)
    _db.session.add(user)
    _db.session.commit()
    return user


@pytest.fixture(scope="session")
def admin_user(app):
    with app.app_context():
        return _make_user("admin", "admin@ft.io", "Admin1234!", "system_admin")


@pytest.fixture(scope="session")
def farm_manager_user(app):
    with app.app_context():
        return _make_user("farmgr", "farm@ft.io", "Farm1234!", "farm_manager")


@pytest.fixture(scope="session")
def logistics_user(app):
    with app.app_context():
        return _make_user("logist", "logistics@ft.io", "Logi1234!", "logistics")


@pytest.fixture(scope="session")
def auditor_user(app):
    with app.app_context():
        return _make_user("audit", "audit@ft.io", "Audi1234!", "auditor")


def _get_token(client, username: str, password: str) -> str:
    """Log in and return the access token string."""
    resp = client.post(
        "/auth/login",
        json={"username": username, "password": password},
    )
    return resp.get_json()["access_token"]


@pytest.fixture(scope="session")
def admin_token(client, admin_user):
    return _get_token(client, "admin", "Admin1234!")


@pytest.fixture(scope="session")
def farm_manager_token(client, farm_manager_user):
    return _get_token(client, "farmgr", "Farm1234!")


@pytest.fixture(scope="session")
def logistics_token(client, logistics_user):
    return _get_token(client, "logist", "Logi1234!")


@pytest.fixture(scope="session")
def auditor_token(client, auditor_user):
    return _get_token(client, "audit", "Audi1234!")
