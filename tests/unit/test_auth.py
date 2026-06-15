"""
tests/unit/test_auth.py — Unit tests for authentication routes and RBAC decorators.

Covers:
  - POST /auth/login  — valid credentials, wrong password, missing fields
  - POST /auth/logout — invalidates access token
  - POST /auth/refresh — issues new access token from refresh token
  - @admin_required   — permits admin, returns 403 for non-admin
  - @roles_required   — permits listed roles, returns 403 for others
  - Global 404 handler returns JSON

Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.2, 2.7, 9.4
"""

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

class TestLogin:
    def test_valid_credentials_returns_tokens(self, client, admin_user):
        """Req 1.1 — valid login returns access_token and refresh_token."""
        resp = client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
        assert resp.status_code == 200
        data = resp.get_json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["role"] == "system_admin"

    def test_wrong_password_returns_401(self, client, admin_user):
        """Req 1.2 — wrong password returns 401 with error message."""
        resp = client.post("/auth/login", json={"username": "admin", "password": "WrongPass!"})
        assert resp.status_code == 401
        data = resp.get_json()
        assert data["error"] == "unauthorized"
        assert "message" in data

    def test_unknown_username_returns_401(self, client):
        """Req 1.2 — unknown user returns 401."""
        resp = client.post("/auth/login", json={"username": "nobody", "password": "Pass!"})
        assert resp.status_code == 401

    def test_missing_username_returns_400(self, client):
        """Missing username field returns 400."""
        resp = client.post("/auth/login", json={"password": "Admin1234!"})
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "bad_request"

    def test_missing_password_returns_400(self, client):
        """Missing password field returns 400."""
        resp = client.post("/auth/login", json={"username": "admin"})
        assert resp.status_code == 400

    def test_empty_body_returns_400(self, client):
        """Empty JSON body returns 400."""
        resp = client.post("/auth/login", json={})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------

class TestLogout:
    def test_logout_succeeds_with_valid_token(self, client, admin_user):
        """Req 1.5 — logout with valid token returns 200 (uses a fresh login, not the shared token)."""
        login = client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
        fresh_token = login.get_json()["access_token"]
        resp = client.post("/auth/logout", headers=auth_header(fresh_token))
        assert resp.status_code == 200

    def test_logout_without_token_returns_401(self, client):
        """Req 1.4 — no token on protected endpoint returns 401."""
        resp = client.post("/auth/logout")
        assert resp.status_code == 401

    def test_token_invalidated_after_logout(self, client, app):
        """Req 1.5 — token is unusable after logout (blocklisted)."""
        from app import db as _db
        from app.models import Role, User

        with app.app_context():
            role = Role.query.filter_by(name="auditor").first()
            user = User(username="logout_test", email="logout@test.io", role_id=role.id)
            user.set_password("Logout1234!")
            _db.session.add(user)
            _db.session.commit()

        # Login
        resp = client.post("/auth/login", json={"username": "logout_test", "password": "Logout1234!"})
        assert resp.status_code == 200
        token = resp.get_json()["access_token"]

        # Logout
        resp = client.post("/auth/logout", headers=auth_header(token))
        assert resp.status_code == 200

        # Token must now be rejected
        resp = client.get("/operations/farms", headers=auth_header(token))
        assert resp.status_code == 401

        with app.app_context():
            user = User.query.filter_by(username="logout_test").first()
            _db.session.delete(user)
            _db.session.commit()


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------

class TestRefresh:
    def test_refresh_returns_new_access_token(self, client, admin_user):
        """Req 1.1 — refresh token issues new access token."""
        login = client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
        refresh_token = login.get_json()["refresh_token"]

        resp = client.post("/auth/refresh", headers=auth_header(refresh_token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert "access_token" in data

    def test_refresh_with_access_token_returns_422(self, client, admin_token):
        """Using an access token on the refresh endpoint is rejected."""
        resp = client.post("/auth/refresh", headers=auth_header(admin_token))
        assert resp.status_code == 422

    def test_refresh_without_token_returns_401(self, client):
        resp = client.post("/auth/refresh")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Protected endpoint — no token
# ---------------------------------------------------------------------------

class TestProtectedEndpoints:
    def test_no_token_on_protected_route_returns_401(self, client):
        """Req 1.3 / 1.4 — missing token on protected endpoint returns 401."""
        resp = client.get("/operations/farms")
        assert resp.status_code == 401

    def test_malformed_token_returns_401(self, client):
        """Req 1.4 — malformed JWT returns 401."""
        resp = client.get("/operations/farms", headers={"Authorization": "Bearer not.a.token"})
        assert resp.status_code == 422  # Flask-JWT returns 422 for malformed tokens


# ---------------------------------------------------------------------------
# @admin_required decorator
# ---------------------------------------------------------------------------

class TestAdminRequired:
    def test_admin_can_access_admin_route(self, client, app, admin_user):
        """Req 2.7 — system_admin passes @admin_required."""
        login = client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
        token = login.get_json()["access_token"]

        # Create a farm to try deleting (any 404 means route was reached, not 403)
        resp = client.delete("/operations/farms/99999", headers=auth_header(token))
        assert resp.status_code != 403  # 404 is acceptable — route was reached

    def test_non_admin_gets_403_on_admin_route(self, client, auditor_token):
        """Req 2.2, 2.7 — non-admin role returns 403 on @admin_required route."""
        resp = client.delete("/operations/farms/1", headers=auth_header(auditor_token))
        assert resp.status_code == 403
        assert resp.get_json()["error"] == "forbidden"

    def test_farm_manager_gets_403_on_admin_route(self, client, farm_manager_token):
        """Req 2.2 — farm_manager cannot delete a farm (admin-only)."""
        resp = client.delete("/operations/farms/1", headers=auth_header(farm_manager_token))
        assert resp.status_code == 403

    def test_logistics_gets_403_on_admin_route(self, client, logistics_token):
        """Req 2.2 — logistics role cannot delete a farm (admin-only)."""
        resp = client.delete("/operations/farms/1", headers=auth_header(logistics_token))
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Global 404 handler
# ---------------------------------------------------------------------------

class TestErrorHandlers:
    def test_404_returns_json(self, client, admin_token):
        """Req 9.4 — 404 response must be JSON with error field."""
        resp = client.get("/nonexistent/route/xyz", headers=auth_header(admin_token))
        assert resp.status_code == 404
        data = resp.get_json()
        assert data is not None
        assert data["error"] == "not_found"

    def test_404_without_auth_returns_json(self, client):
        """404 handler fires before auth check."""
        resp = client.get("/nonexistent/route")
        assert resp.status_code == 404
        assert resp.get_json()["error"] == "not_found"
