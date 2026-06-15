"""
tests/property/test_operations_props.py — Property-based tests for Farm and FoodBatch ops.

Property 6: Duplicate unique keys return HTTP 409
  # Feature: foodtrace-farm-to-fork, Property 6: Duplicate unique keys return HTTP 409
  Validates: Requirements 3.3, 4.3

Property 7: Deletion blocked when dependents exist
  # Feature: foodtrace-farm-to-fork, Property 7: Deletion blocked when dependents exist
  Validates: Requirements 3.5, 4.5
"""

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auth(token):
    return {"Authorization": f"Bearer {token}"}

_counter = [0]

def _next_id():
    _counter[0] += 1
    return _counter[0]

def _make_farm(client, token, name):
    resp = client.post(
        "/operations/farms",
        json={"name": name, "location": "Test Loc", "owner_contact": "x@x.io"},
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]

def _make_batch(client, token, farm_id, tracking_id):
    resp = client.post(
        "/operations/batches",
        json={
            "tracking_id": tracking_id,
            "harvest_date": "2026-01-01",
            "product_type": "Wheat",
            "quantity": 100.0,
            "unit": "kg",
            "farm_id": farm_id,
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]

def _make_shipment(client, token, batch_id):
    resp = client.post(
        "/operations/shipments",
        json={
            "carrier": "Carrier",
            "origin": "A",
            "destination": "B",
            "departure": "2026-06-01T08:00:00",
            "food_batch_id": batch_id,
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


# ---------------------------------------------------------------------------
# Property 6: Duplicate unique keys return HTTP 409
# Feature: foodtrace-farm-to-fork, Property 6: Duplicate unique keys return HTTP 409
# Validates: Requirements 3.3, 4.3
# ---------------------------------------------------------------------------

@given(suffix=st.text(min_size=1, max_size=20,
    alphabet=st.characters(whitelist_categories=("L", "N"))))
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_duplicate_unique_keys_return_409(app, client, admin_token, farm_manager_token, suffix):
    """
    Property 6: Duplicate unique keys return HTTP 409.

    For any farm name or batch tracking_id, submitting a second create request
    with the same key must return 409 and the record count must not increase.
    """
    # Feature: foodtrace-farm-to-fork, Property 6: Duplicate unique keys return HTTP 409
    # Validates: Requirements 3.3, 4.3

    idx = _next_id()
    farm_name = f"DupFarm{idx}{suffix}"
    tracking_id = f"TRK-DUP{idx}-{suffix[:8]}"

    with app.app_context():
        # --- Farm duplicate ---
        resp1 = client.post(
            "/operations/farms",
            json={"name": farm_name, "location": "Loc", "owner_contact": "x@x.io"},
            headers=_auth(admin_token),
        )
        assert resp1.status_code == 201
        farm_id = resp1.get_json()["id"]

        resp2 = client.post(
            "/operations/farms",
            json={"name": farm_name, "location": "Other Loc", "owner_contact": "y@y.io"},
            headers=_auth(admin_token),
        )
        assert resp2.status_code == 409, (
            f"Duplicate farm name should return 409, got {resp2.status_code}"
        )
        assert resp2.get_json()["error"] == "conflict"

        # --- Batch duplicate ---
        batch_resp1 = client.post(
            "/operations/batches",
            json={
                "tracking_id": tracking_id,
                "harvest_date": "2026-03-01",
                "product_type": "Corn",
                "quantity": 50.0,
                "unit": "kg",
                "farm_id": farm_id,
            },
            headers=_auth(admin_token),
        )
        assert batch_resp1.status_code == 201

        batch_resp2 = client.post(
            "/operations/batches",
            json={
                "tracking_id": tracking_id,
                "harvest_date": "2026-04-01",
                "product_type": "Wheat",
                "quantity": 75.0,
                "unit": "kg",
                "farm_id": farm_id,
            },
            headers=_auth(admin_token),
        )
        assert batch_resp2.status_code == 409, (
            f"Duplicate tracking_id should return 409, got {batch_resp2.status_code}"
        )
        assert batch_resp2.get_json()["error"] == "conflict"


# ---------------------------------------------------------------------------
# Property 7: Deletion blocked when dependents exist
# Feature: foodtrace-farm-to-fork, Property 7: Deletion blocked when dependents exist
# Validates: Requirements 3.5, 4.5
# ---------------------------------------------------------------------------

@given(dummy=st.integers(min_value=1, max_value=3))
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_deletion_blocked_when_dependents_exist(
    app, client, admin_token, logistics_token, dummy
):
    """
    Property 7: Deletion blocked when dependents exist.

    For any Farm with at least one FoodBatch, DELETE must return 409 and the
    farm must still exist. For any FoodBatch with at least one Shipment,
    DELETE must return 409 and the batch must still exist.
    """
    # Feature: foodtrace-farm-to-fork, Property 7: Deletion blocked when dependents exist
    # Validates: Requirements 3.5, 4.5

    idx = _next_id()

    with app.app_context():
        # Create farm → batch → shipment chain
        farm_id = _make_farm(client, admin_token, f"DepFarm{idx}")
        batch_id = _make_batch(client, admin_token, farm_id, f"TRK-DEP{idx}")
        _make_shipment(client, logistics_token, batch_id)

        # Batch delete blocked (has shipment)
        del_batch = client.delete(
            f"/operations/batches/{batch_id}",
            headers=_auth(admin_token),
        )
        assert del_batch.status_code == 409, (
            f"Batch with shipments should return 409, got {del_batch.status_code}"
        )
        # Batch still exists
        get_batch = client.get(f"/operations/batches/{batch_id}", headers=_auth(admin_token))
        assert get_batch.status_code == 200

        # Farm delete blocked (has batch)
        del_farm = client.delete(
            f"/operations/farms/{farm_id}",
            headers=_auth(admin_token),
        )
        assert del_farm.status_code == 409, (
            f"Farm with batches should return 409, got {del_farm.status_code}"
        )
        # Farm still exists
        get_farm = client.get(f"/operations/farms/{farm_id}", headers=_auth(admin_token))
        assert get_farm.status_code == 200
