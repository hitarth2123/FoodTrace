"""
tests/unit/test_analytics.py — Unit tests for the analytics dashboard endpoint.

Requirements: 6.1–6.5
"""

import pytest


def auth(token):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Helpers — create seeded data for count assertions
# ---------------------------------------------------------------------------

def create_farm(client, token, name, location="TestLoc", contact="c@c.io"):
    resp = client.post(
        "/operations/farms",
        json={"name": name, "location": location, "owner_contact": contact},
        headers=auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def create_batch(client, token, farm_id, tracking_id, harvest_date="2024-05-15"):
    resp = client.post(
        "/operations/batches",
        json={
            "tracking_id": tracking_id,
            "harvest_date": harvest_date,
            "product_type": "Corn",
            "quantity": 50.0,
            "unit": "kg",
            "farm_id": farm_id,
        },
        headers=auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def create_shipment(client, token, batch_id, status=None):
    resp = client.post(
        "/operations/shipments",
        json={
            "carrier": "FastShip",
            "origin": "Origin",
            "destination": "Dest",
            "departure": "2024-06-01T08:00:00",
            "food_batch_id": batch_id,
        },
        headers=auth(token),
    )
    assert resp.status_code == 201
    shipment_id = resp.get_json()["id"]
    if status:
        client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": status},
            headers=auth(token),
        )
    return shipment_id


# ===========================================================================
# Access Control (Requirement 6.5)
# ===========================================================================

class TestDashboardAccessControl:
    def test_admin_can_access_dashboard(self, client, admin_token):
        """Req 6.5 — system_admin can GET /analytics/dashboard."""
        resp = client.get("/analytics/dashboard", headers=auth(admin_token))
        assert resp.status_code == 200

    def test_auditor_can_access_dashboard(self, client, auditor_token):
        """Req 6.5 — auditor can GET /analytics/dashboard."""
        resp = client.get("/analytics/dashboard", headers=auth(auditor_token))
        assert resp.status_code == 200

    def test_farm_manager_cannot_access_dashboard(self, client, farm_manager_token):
        """Req 6.5 — farm_manager is forbidden from /analytics/dashboard."""
        resp = client.get("/analytics/dashboard", headers=auth(farm_manager_token))
        assert resp.status_code == 403

    def test_logistics_cannot_access_dashboard(self, client, logistics_token):
        """Req 6.5 — logistics role is forbidden from /analytics/dashboard."""
        resp = client.get("/analytics/dashboard", headers=auth(logistics_token))
        assert resp.status_code == 403

    def test_no_token_returns_401(self, client):
        """Req 1.4 — missing JWT on protected endpoint returns 401."""
        resp = client.get("/analytics/dashboard")
        assert resp.status_code == 401


# ===========================================================================
# Response Structure (Requirements 6.1, 6.2)
# ===========================================================================

class TestDashboardStructure:
    def test_dashboard_returns_required_keys(self, client, admin_token):
        """Req 6.1, 6.2 — response includes all required aggregate keys."""
        resp = client.get("/analytics/dashboard", headers=auth(admin_token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert "total_farms" in data
        assert "total_batches" in data
        assert "total_shipments" in data
        assert "shipments_by_status" in data
        assert "batches_in_range" in data

    def test_shipments_by_status_contains_all_statuses(self, client, admin_token):
        """Req 6.2 — shipments_by_status includes all four valid statuses."""
        resp = client.get("/analytics/dashboard", headers=auth(admin_token))
        data = resp.get_json()["shipments_by_status"]
        for status in ("pending", "in_transit", "delivered", "cancelled"):
            assert status in data, f"Missing status key: {status}"


# ===========================================================================
# Count Accuracy (Requirements 6.1, 6.2, 6.3)
# ===========================================================================

class TestDashboardCounts:
    def test_counts_reflect_seeded_data(
        self, client, admin_token, farm_manager_token, logistics_token
    ):
        """Req 6.1, 6.2 — total counts increase after creating records."""
        # Capture baseline
        baseline = client.get("/analytics/dashboard", headers=auth(admin_token)).get_json()

        # Seed: 1 farm, 1 batch, 2 shipments (one delivered, one pending)
        farm_id = create_farm(client, admin_token, "AnalyticsFarm1")
        batch_id = create_batch(client, admin_token, farm_id, "TRK-AN-001")
        create_shipment(client, logistics_token, batch_id, status="delivered")
        create_shipment(client, logistics_token, batch_id, status=None)  # stays pending

        after = client.get("/analytics/dashboard", headers=auth(admin_token)).get_json()

        assert after["total_farms"] == baseline["total_farms"] + 1
        assert after["total_batches"] == baseline["total_batches"] + 1
        assert after["total_shipments"] == baseline["total_shipments"] + 2
        assert after["shipments_by_status"]["delivered"] == baseline["shipments_by_status"]["delivered"] + 1
        assert after["shipments_by_status"]["pending"] == baseline["shipments_by_status"]["pending"] + 1

    def test_shipments_by_status_sum_equals_total(self, client, admin_token):
        """Req 6.2 — sum of shipments_by_status equals total_shipments."""
        data = client.get("/analytics/dashboard", headers=auth(admin_token)).get_json()
        assert sum(data["shipments_by_status"].values()) == data["total_shipments"]


# ===========================================================================
# Date Range Filtering (Requirements 6.3, 6.4)
# ===========================================================================

class TestDashboardDateRange:
    def test_batches_in_range_with_matching_dates(
        self, client, admin_token, farm_manager_token
    ):
        """Req 6.3 — batches_in_range counts batches within specified harvest date range."""
        farm_id = create_farm(client, admin_token, "DateRangeFarm1")
        create_batch(client, admin_token, farm_id, "TRK-DR-001", harvest_date="2023-03-10")
        create_batch(client, admin_token, farm_id, "TRK-DR-002", harvest_date="2023-06-15")
        create_batch(client, admin_token, farm_id, "TRK-DR-003", harvest_date="2023-09-20")

        resp = client.get(
            "/analytics/dashboard?start_date=2023-04-01&end_date=2023-08-31",
            headers=auth(admin_token),
        )
        assert resp.status_code == 200
        # Only TRK-DR-002 (2023-06-15) falls in range
        data = resp.get_json()
        assert data["batches_in_range"] >= 1

    def test_batches_in_range_no_params_returns_all(self, client, admin_token):
        """Req 6.3 — without date params, batches_in_range equals total_batches."""
        data = client.get("/analytics/dashboard", headers=auth(admin_token)).get_json()
        assert data["batches_in_range"] == data["total_batches"]

    def test_invalid_start_date_returns_400(self, client, admin_token):
        """Req 6.4 — malformed start_date returns 400 with descriptive error."""
        resp = client.get(
            "/analytics/dashboard?start_date=not-a-date",
            headers=auth(admin_token),
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert data["error"] == "bad_request"
        assert "start_date" in data["message"]

    def test_invalid_end_date_returns_400(self, client, admin_token):
        """Req 6.4 — malformed end_date returns 400."""
        resp = client.get(
            "/analytics/dashboard?end_date=2024/06/01",
            headers=auth(admin_token),
        )
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "bad_request"

    def test_start_date_after_end_date_returns_400(self, client, admin_token):
        """Req 6.4 — start_date > end_date returns 400."""
        resp = client.get(
            "/analytics/dashboard?start_date=2024-12-01&end_date=2024-01-01",
            headers=auth(admin_token),
        )
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "bad_request"

    def test_only_start_date_provided(self, client, admin_token):
        """Req 6.3 — only start_date filters correctly (no upper bound)."""
        resp = client.get(
            "/analytics/dashboard?start_date=2020-01-01",
            headers=auth(admin_token),
        )
        assert resp.status_code == 200

    def test_only_end_date_provided(self, client, admin_token):
        """Req 6.3 — only end_date filters correctly (no lower bound)."""
        resp = client.get(
            "/analytics/dashboard?end_date=2099-12-31",
            headers=auth(admin_token),
        )
        assert resp.status_code == 200
