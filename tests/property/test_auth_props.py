"""
tests/property/test_auth_props.py — Property-based tests for authentication.

Property 4: Passwords are never stored in plaintext
  # Feature: foodtrace-farm-to-fork, Property 4: Passwords are never stored in plaintext
  Validates: Requirements 1.6

Note: Properties 1, 2, 3 (login/logout JWT flows) are included here too and
will be fully exercisable once the auth routes are wired in Task 3.
"""

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app import db as _db
from app.models import Role, User


# ---------------------------------------------------------------------------
# Property 4: Passwords are never stored in plaintext
# Feature: foodtrace-farm-to-fork, Property 4: Passwords are never stored in plaintext
# Validates: Requirements 1.6
# ---------------------------------------------------------------------------

@given(password=st.text(min_size=1, max_size=72))
@settings(
    max_examples=100,
    deadline=None,  # bcrypt is intentionally slow — disable timing deadline
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_password_never_stored_as_plaintext(app, password):
    """
    For any non-empty password string, the stored password_hash must not
    equal the plaintext password. Bcrypt always produces a distinct hash.
    """
    with app.app_context():
        role = Role.query.filter_by(name="auditor").first()
        # Use a unique username derived from the password hash to avoid collisions
        import hashlib
        uid = hashlib.md5(password.encode("utf-8", errors="replace")).hexdigest()[:12]
        username = f"prop4_{uid}"
        email = f"{uid}@prop4.io"

        # Clean up any leftover from a previous run
        existing = User.query.filter_by(username=username).first()
        if existing:
            _db.session.delete(existing)
            _db.session.commit()

        user = User(username=username, email=email, role_id=role.id)
        user.set_password(password)
        _db.session.add(user)
        _db.session.commit()

        # Core property assertion
        assert user.password_hash != password, (
            f"Password '{password}' was stored as plaintext!"
        )

        # Cleanup
        _db.session.delete(user)
        _db.session.commit()


# ---------------------------------------------------------------------------
# Property 1: Invalid credentials always rejected
# Feature: foodtrace-farm-to-fork, Property 1: Invalid credentials always rejected
# Validates: Requirements 1.2
# ---------------------------------------------------------------------------

@given(
    username=st.text(min_size=1, max_size=40),
    password=st.text(min_size=1, max_size=72),
)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_invalid_credentials_always_rejected(app, client, username, password):
    """
    Property 1: Invalid credentials always rejected.

    For any username/password pair that does not match a registered user,
    POST /auth/login must return HTTP 401.
    """
    # Feature: foodtrace-farm-to-fork, Property 1: Invalid credentials always rejected
    # Validates: Requirements 1.2

    # Use a prefix that will never match real usernames in the DB
    username = f"__invalid__{username}"

    with app.app_context():
        resp = client.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        assert resp.status_code == 401, (
            f"Expected 401 for unknown user '{username}', got {resp.status_code}"
        )


# ---------------------------------------------------------------------------
# Property 2: JWT round-trip — login produces a verifiable token
# Feature: foodtrace-farm-to-fork, Property 2: JWT round-trip
# Validates: Requirements 1.1, 1.3
# ---------------------------------------------------------------------------

@given(dummy=st.just(None))  # no random input needed — uses a fresh user each run
@settings(
    max_examples=10,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_jwt_round_trip(app, client, dummy):
    """
    Property 2: JWT round-trip.

    For any registered user with valid credentials, POST /auth/login returns
    a JWT that grants access to protected endpoints (GET /operations/farms).
    """
    # Feature: foodtrace-farm-to-fork, Property 2: JWT round-trip
    # Validates: Requirements 1.1, 1.3

    with app.app_context():
        import hashlib, time
        uid = hashlib.md5(str(time.time()).encode()).hexdigest()[:10]
        username = f"prop2_{uid}"
        email = f"{uid}@prop2.io"
        password = "Prop2Pass!"

        role = Role.query.filter_by(name="auditor").first()
        user = User(username=username, email=email, role_id=role.id)
        user.set_password(password)
        _db.session.add(user)
        _db.session.commit()

        # Login with valid credentials
        login_resp = client.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        assert login_resp.status_code == 200, (
            f"Valid credentials should return 200, got {login_resp.status_code}"
        )
        data = login_resp.get_json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["role"] == "auditor"

        token = data["access_token"]

        # Token must grant access to protected endpoint
        protected_resp = client.get(
            "/operations/farms",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert protected_resp.status_code == 200, (
            f"Valid JWT should grant access (200), got {protected_resp.status_code}"
        )

        # Cleanup
        _db.session.delete(user)
        _db.session.commit()


# ---------------------------------------------------------------------------
# Property 3: Logout invalidates the token
# Feature: foodtrace-farm-to-fork, Property 3: Logout invalidates token
# Validates: Requirements 1.5
# ---------------------------------------------------------------------------

@given(dummy=st.just(None))
@settings(
    max_examples=10,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_logout_invalidates_token(app, client, dummy):
    """
    Property 3: Logout invalidates the token.

    For any user who logs in and then logs out, re-using the access token
    on any protected endpoint must return HTTP 401.
    """
    # Feature: foodtrace-farm-to-fork, Property 3: Logout invalidates token
    # Validates: Requirements 1.5

    with app.app_context():
        import hashlib, time
        uid = hashlib.md5(str(time.time()).encode()).hexdigest()[:10]
        username = f"prop3_{uid}"
        email = f"{uid}@prop3.io"

        role = Role.query.filter_by(name="auditor").first()
        user = User(username=username, email=email, role_id=role.id)
        user.set_password("Prop3Pass!")
        _db.session.add(user)
        _db.session.commit()

        # Login
        login_resp = client.post(
            "/auth/login",
            json={"username": username, "password": "Prop3Pass!"},
        )
        assert login_resp.status_code == 200
        token = login_resp.get_json()["access_token"]

        # Confirm token works
        before = client.get("/operations/farms", headers={"Authorization": f"Bearer {token}"})
        assert before.status_code == 200

        # Logout
        logout_resp = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        assert logout_resp.status_code == 200

        # Token must now be rejected
        after = client.get("/operations/farms", headers={"Authorization": f"Bearer {token}"})
        assert after.status_code == 401, (
            f"Blocklisted token should return 401, got {after.status_code}"
        )

        # Cleanup
        _db.session.delete(user)
        _db.session.commit()
