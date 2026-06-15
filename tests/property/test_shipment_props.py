"""
tests/property/test_shipment_props.py — Property-based tests for Shipment routes.

Property 5: RBAC access matrix is enforced
  # Feature: foodtrace-farm-to-fork, Property 5: RBAC access matrix is enforced
  Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6

Property 8: Shipment status domain is enforced
  # Feature: foodtrace-farm-to-fork, Property 8: Shipment status domain is enforced
  Validates: Requirements 5.3, 5.4

Property 9: Temperature log round-trip
  # Feature: foodtrace-farm-to-fork, Property 9: Temperature log round-trip
  Validates: Requirements 5.5, 5.6
"""

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.models import VALID_STATUSES

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _make_farm(client, token, name):
    resp = client.post(
        "/operations/farms",
        json={"name": name, "location": "Test Location", "owner_contact": "test@test.io"},
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def _make_batch(client, token, farm_id, tracking_id):
    resp = client.post(
        "/operations/batches",
        json={
            "tracking_id": tracking_id,
            "harvest_date": "2024-06-01",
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
            "carrier": "TestCarrier",
            "origin": "Origin City",
            "destination": "Dest City",
            "departure": "2024-07-01T08:00:00",
            "food_batch_id": batch_id,
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


# ---------------------------------------------------------------------------
# Property 5: RBAC access matrix is enforced
# Feature: foodtrace-farm-to-fork, Property 5: RBAC access matrix is enforced
# Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6
# ---------------------------------------------------------------------------

# We use a counter to generate unique names across hypothesis runs
_prop5_counter = [0]


@given(
    carrier=st.text(min_size=1, max_size=40, alphabet=st.characters(whitelist_categories=("L", "N"))),
    origin=st.text(min_size=1, max_size=40, alphabet=st.characters(whitelist_categories=("L", "N"))),
    destination=st.text(min_size=1, max_size=40, alphabet=st.characters(whitelist_categories=("L", "N"))),
)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_rbac_shipment_access_matrix(
    app, client, admin_token, logistics_token, auditor_token, farm_manager_token,
    carrier, origin, destination
):
    """
    Property 5: RBAC access matrix is enforced.

    For any user with any role accessing shipment write endpoints:
    - Logistics: 201 on POST shipments
    - Auditor: 403 on POST shipments
    - Farm Manager: 403 on POST shipments
    - Admin: 201 on DELETE shipments; non-admin logistics: 403 on DELETE
    """
    # Feature: foodtrace-farm-to-fork, Property 5: RBAC access matrix is enforced
    # Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6

    _prop5_counter[0] += 1
    idx = _prop5_counter[0]

    with app.app_context():
        farm_id = _make_farm(client, admin_token, f"RBACFarm{idx}")
        batch_id = _make_batch(client, admin_token, farm_id, f"TRK-RBAC-{idx}")

        payload = {
            "carrier": carrier or "Carrier",
            "origin": origin or "A",
            "destination": destination or "B",
            "departure": "2024-07-01T08:00:00",
            "food_batch_id": batch_id,
        }

        # Logistics can POST
        resp_logistics = client.post("/operations/shipments", json=payload, headers=_auth(logistics_token))
        assert resp_logistics.status_code == 201, (
            f"Logistics should create shipment (201), got {resp_logistics.status_code}"
        )
        shipment_id = resp_logistics.get_json()["id"]

        # Auditor cannot POST — Req 2.6
        resp_auditor = client.post("/operations/shipments", json=payload, headers=_auth(auditor_token))
        assert resp_auditor.status_code == 403, (
            f"Auditor should be forbidden (403) on POST, got {resp_auditor.status_code}"
        )

        # Farm Manager cannot POST shipments — Req 2.4 (only logistics/admin)
        resp_fm = client.post("/operations/shipments", json=payload, headers=_auth(farm_manager_token))
        assert resp_fm.status_code == 403, (
            f"Farm Manager should be forbidden (403) on POST shipments, got {resp_fm.status_code}"
        )

        # Logistics cannot DELETE — admin-only, Req 2.2
        resp_del_logistics = client.delete(
            f"/operations/shipments/{shipment_id}", headers=_auth(logistics_token)
        )
        assert resp_del_logistics.status_code == 403, (
            f"Logistics should be forbidden (403) on DELETE, got {resp_del_logistics.status_code}"
        )

        # Auditor can GET — Req 2.5
        resp_get_auditor = client.get("/operations/shipments", headers=_auth(auditor_token))
        assert resp_get_auditor.status_code == 200, (
            f"Auditor should be able to GET (200), got {resp_get_auditor.status_code}"
        )

        # Admin can DELETE — cleanup
        resp_del_admin = client.delete(
            f"/operations/shipments/{shipment_id}", headers=_auth(admin_token)
        )
        assert resp_del_admin.status_code == 204


# ---------------------------------------------------------------------------
# Property 8: Shipment status domain is enforced
# Feature: foodtrace-farm-to-fork, Property 8: Shipment status domain is enforced
# Validates: Requirements 5.3, 5.4
# ---------------------------------------------------------------------------

_prop8_counter = [0]

# Strategy: any string that is NOT in VALID_STATUSES
invalid_status_st = st.text(min_size=1, max_size=30).filter(
    lambda s: s not in VALID_STATUSES
)


@given(
    valid_status=st.sampled_from(sorted(VALID_STATUSES)),
    invalid_status=invalid_status_st,
)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_shipment_status_domain_enforced(
    app, client, admin_token, logistics_token, valid_status, invalid_status
):
    """
    Property 8: Shipment status domain is enforced.

    For any valid status string, the update must succeed (200).
    For any invalid status string, the update must return 400.
    """
    # Feature: foodtrace-farm-to-fork, Property 8: Shipment status domain is enforced
    # Validates: Requirements 5.3, 5.4

    _prop8_counter[0] += 1
    idx = _prop8_counter[0]

    with app.app_context():
        farm_id = _make_farm(client, admin_token, f"Stat8Farm{idx}")
        batch_id = _make_batch(client, admin_token, farm_id, f"TRK-STAT8-{idx}")
        shipment_id = _make_shipment(client, logistics_token, batch_id)

        # Valid status → 200
        resp_valid = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": valid_status},
            headers=_auth(logistics_token),
        )
        assert resp_valid.status_code == 200, (
            f"Valid status '{valid_status}' should return 200, got {resp_valid.status_code}"
        )
        assert resp_valid.get_json()["status"] == valid_status

        # Invalid status → 400
        resp_invalid = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": invalid_status},
            headers=_auth(logistics_token),
        )
        assert resp_invalid.status_code == 400, (
            f"Invalid status '{invalid_status}' should return 400, got {resp_invalid.status_code}"
        )

        # Cleanup
        client.delete(f"/operations/shipments/{shipment_id}", headers=_auth(admin_token))


# ---------------------------------------------------------------------------
# Property 9: Temperature log round-trip
# Feature: foodtrace-farm-to-fork, Property 9: Temperature log round-trip
# Validates: Requirements 5.5, 5.6
# ---------------------------------------------------------------------------

_prop9_counter = [0]

# Strategy: a list of temperature log entries
temp_entry_st = st.fixed_dictionaries({
    "timestamp": st.datetimes().map(lambda d: d.isoformat()),
    "temperature": st.floats(min_value=-50.0, max_value=100.0, allow_nan=False, allow_infinity=False),
})
temp_log_st = st.lists(temp_entry_st, min_size=1, max_size=10)


@given(entries=temp_log_st)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_temperature_log_round_trip(
    app, client, admin_token, logistics_token, entries
):
    """
    Property 9: Temperature log round-trip.

    For any list of temperature log entries, storing them on a Shipment and
    then retrieving that Shipment must return an identical list.
    """
    # Feature: foodtrace-farm-to-fork, Property 9: Temperature log round-trip
    # Validates: Requirements 5.5, 5.6

    _prop9_counter[0] += 1
    idx = _prop9_counter[0]

    with app.app_context():
        farm_id = _make_farm(client, admin_token, f"TempFarm{idx}")
        batch_id = _make_batch(client, admin_token, farm_id, f"TRK-TEMP9-{idx}")
        shipment_id = _make_shipment(client, logistics_token, batch_id)

        # Store temperature log entries
        resp_put = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"temperature_log": entries},
            headers=_auth(logistics_token),
        )
        assert resp_put.status_code == 200

        # Retrieve and compare
        resp_get = client.get(
            f"/operations/shipments/{shipment_id}",
            headers=_auth(logistics_token),
        )
        assert resp_get.status_code == 200
        returned_log = resp_get.get_json()["temperature_log"]

        assert len(returned_log) == len(entries), (
            f"Expected {len(entries)} entries, got {len(returned_log)}"
        )
        for stored, original in zip(returned_log, entries):
            assert stored["timestamp"] == original["timestamp"], (
                f"Timestamp mismatch: {stored['timestamp']} != {original['timestamp']}"
            )
            assert stored["temperature"] == original["temperature"], (
                f"Temperature mismatch: {stored['temperature']} != {original['temperature']}"
            )

        # Cleanup
        client.delete(f"/operations/shipments/{shipment_id}", headers=_auth(admin_token))
