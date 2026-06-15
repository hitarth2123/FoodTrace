"""
tests/property/test_analytics_props.py — Property-based tests for analytics dashboard.

Property 10: Dashboard counts are accurate
  # Feature: foodtrace-farm-to-fork, Property 10: Dashboard counts are accurate
  Validates: Requirements 6.1, 6.2, 6.3

Property 11: Dashboard access control
  # Feature: foodtrace-farm-to-fork, Property 11: Dashboard access control
  Validates: Requirements 6.5
"""

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.models import VALID_STATUSES

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auth(token):
    return {"Authorization": f"Bearer {token}"}


_counter = [0]


def _next_id():
    _counter[0] += 1
    return _counter[0]


def _seed_farm(client, token, idx):
    resp = client.post(
        "/operations/farms",
        json={"name": f"PropFarm{idx}", "location": "Loc", "owner_contact": "x@x.io"},
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def _seed_batch(client, token, farm_id, idx, harvest_date="2024-06-01"):
    resp = client.post(
        "/operations/batches",
        json={
            "tracking_id": f"TRK-PROP-{idx}",
            "harvest_date": harvest_date,
            "product_type": "Wheat",
            "quantity": 10.0,
            "unit": "kg",
            "farm_id": farm_id,
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def _seed_shipment(client, token, batch_id, status="pending"):
    resp = client.post(
        "/operations/shipments",
        json={
            "carrier": "Carrier",
            "origin": "A",
            "destination": "B",
            "departure": "2024-07-01T08:00:00",
            "food_batch_id": batch_id,
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    shipment_id = resp.get_json()["id"]
    if status != "pending":
        client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": status},
            headers=_auth(token),
        )
    return shipment_id


# ---------------------------------------------------------------------------
# Property 10: Dashboard counts are accurate
# Feature: foodtrace-farm-to-fork, Property 10: Dashboard counts are accurate
# Validates: Requirements 6.1, 6.2, 6.3
# ---------------------------------------------------------------------------

@given(
    n_farms=st.integers(min_value=1, max_value=3),
    n_batches=st.integers(min_value=1, max_value=3),
    statuses=st.lists(
        st.sampled_from(sorted(VALID_STATUSES)),
        min_size=1,
        max_size=4,
    ),
)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_dashboard_counts_are_accurate(
    app, client, admin_token, logistics_token,
    n_farms, n_batches, statuses
):
    """
    Property 10: Dashboard counts are accurate.

    For any database state with N farms, M batches, and K shipments,
    the dashboard must return matching totals and correct status breakdown.
    """
    # Feature: foodtrace-farm-to-fork, Property 10: Dashboard counts are accurate
    # Validates: Requirements 6.1, 6.2, 6.3

    with app.app_context():
        # Capture baseline before seeding
        baseline = client.get("/analytics/dashboard", headers=_auth(admin_token)).get_json()

        # Seed farms
        farm_ids = []
        for _ in range(n_farms):
            idx = _next_id()
            farm_ids.append(_seed_farm(client, admin_token, idx))

        # Seed batches (distributed across farms)
        batch_ids = []
        for i in range(n_batches):
            idx = _next_id()
            farm_id = farm_ids[i % len(farm_ids)]
            batch_ids.append(_seed_batch(client, admin_token, farm_id, idx))

        # Seed shipments with given statuses
        status_counts = {s: 0 for s in VALID_STATUSES}
        for i, status in enumerate(statuses):
            batch_id = batch_ids[i % len(batch_ids)]
            _seed_shipment(client, logistics_token, batch_id, status=status)
            status_counts[status] += 1

        # Query dashboard after seeding
        after = client.get("/analytics/dashboard", headers=_auth(admin_token)).get_json()

        # Verify total counts increased by exactly what we seeded
        assert after["total_farms"] == baseline["total_farms"] + n_farms, (
            f"Expected {baseline['total_farms'] + n_farms} farms, got {after['total_farms']}"
        )
        assert after["total_batches"] == baseline["total_batches"] + n_batches, (
            f"Expected {baseline['total_batches'] + n_batches} batches, got {after['total_batches']}"
        )
        assert after["total_shipments"] == baseline["total_shipments"] + len(statuses), (
            f"Expected {baseline['total_shipments'] + len(statuses)} shipments, "
            f"got {after['total_shipments']}"
        )

        # Verify status breakdown reflects what we seeded
        for status in VALID_STATUSES:
            expected = baseline["shipments_by_status"][status] + status_counts[status]
            actual = after["shipments_by_status"][status]
            assert actual == expected, (
                f"Status '{status}': expected {expected}, got {actual}"
            )

        # Verify sum of status counts equals total_shipments
        assert sum(after["shipments_by_status"].values()) == after["total_shipments"]

        # Verify batches_in_range without params equals total_batches
        assert after["batches_in_range"] == after["total_batches"]


# ---------------------------------------------------------------------------
# Property 11: Dashboard access control
# Feature: foodtrace-farm-to-fork, Property 11: Dashboard access control
# Validates: Requirements 6.5
# ---------------------------------------------------------------------------

# Roles that must be denied dashboard access
_forbidden_roles = ["farm_manager", "logistics"]

@given(role=st.sampled_from(_forbidden_roles))
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_dashboard_access_control(
    app, client, farm_manager_token, logistics_token, admin_token, auditor_token,
    role
):
    """
    Property 11: Dashboard access control.

    For any user with a role other than system_admin or auditor,
    GET /analytics/dashboard must return HTTP 403.
    Admin and auditor must always get 200.
    """
    # Feature: foodtrace-farm-to-fork, Property 11: Dashboard access control
    # Validates: Requirements 6.5

    token_map = {
        "farm_manager": farm_manager_token,
        "logistics": logistics_token,
    }
    token = token_map[role]

    # Forbidden roles → 403
    resp = client.get("/analytics/dashboard", headers=_auth(token))
    assert resp.status_code == 403, (
        f"Role '{role}' should be forbidden (403), got {resp.status_code}"
    )

    # Permitted roles always work
    resp_admin = client.get("/analytics/dashboard", headers=_auth(admin_token))
    assert resp_admin.status_code == 200

    resp_auditor = client.get("/analytics/dashboard", headers=_auth(auditor_token))
    assert resp_auditor.status_code == 200
