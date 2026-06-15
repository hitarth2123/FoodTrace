"""
tests/unit/test_operations.py — Unit tests for Farm, FoodBatch, and Shipment CRUD routes.

Requirements: 3.1–3.5, 4.1–4.5, 5.1–5.6
"""

import pytest


def auth(token):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Shared fixture helpers
# ---------------------------------------------------------------------------

def create_farm(client, token, name="Test Farm", location="Ontario", contact="test@farm.io"):
    return client.post(
        "/operations/farms",
        json={"name": name, "location": location, "owner_contact": contact},
        headers=auth(token),
    )


def create_batch(client, token, farm_id, tracking_id="TRK-001"):
    return client.post(
        "/operations/batches",
        json={
            "tracking_id": tracking_id,
            "harvest_date": "2024-06-01",
            "product_type": "Wheat",
            "quantity": 100.0,
            "unit": "kg",
            "farm_id": farm_id,
        },
        headers=auth(token),
    )


# ===========================================================================
# Farm CRUD
# ===========================================================================

class TestFarmCreate:
    def test_create_farm_returns_201(self, client, farm_manager_token):
        """Req 3.1, 3.2 — valid create returns 201 with all fields."""
        resp = create_farm(client, farm_manager_token, name="CreateFarm1")
        assert resp.status_code == 201
        d = resp.get_json()
        assert d["name"] == "CreateFarm1"
        assert d["location"] == "Ontario"
        assert "batch_ids" in d

    def test_create_farm_missing_name_returns_400(self, client, farm_manager_token):
        """Req 3.2 — missing required field returns 400."""
        resp = client.post(
            "/operations/farms",
            json={"location": "BC", "owner_contact": "x@x.io"},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "bad_request"

    def test_create_farm_missing_location_returns_400(self, client, farm_manager_token):
        resp = client.post(
            "/operations/farms",
            json={"name": "FarmX", "owner_contact": "x@x.io"},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 400

    def test_duplicate_farm_name_returns_409(self, client, farm_manager_token):
        """Req 3.3 — duplicate name returns 409."""
        create_farm(client, farm_manager_token, name="DupFarm")
        resp = create_farm(client, farm_manager_token, name="DupFarm")
        assert resp.status_code == 409
        assert resp.get_json()["error"] == "conflict"

    def test_auditor_cannot_create_farm(self, client, auditor_token):
        """Req 2.6 — auditor POST returns 403."""
        resp = create_farm(client, auditor_token, name="AuditFarm")
        assert resp.status_code == 403

    def test_logistics_cannot_create_farm(self, client, logistics_token):
        """Logistics role cannot create farms."""
        resp = create_farm(client, logistics_token, name="LogFarm")
        assert resp.status_code == 403


class TestFarmRead:
    def test_list_farms_returns_200(self, client, admin_token):
        """Req 3.1 — list endpoint returns 200 and farms array."""
        resp = client.get("/operations/farms", headers=auth(admin_token))
        assert resp.status_code == 200
        assert "farms" in resp.get_json()

    def test_get_farm_by_id_returns_batch_ids(self, client, admin_token, farm_manager_token):
        """Req 3.4 — GET by ID includes batch_ids list."""
        farm_resp = create_farm(client, farm_manager_token, name="ReadFarm1")
        farm_id = farm_resp.get_json()["id"]
        create_batch(client, farm_manager_token, farm_id, "TRK-READ-001")

        resp = client.get(f"/operations/farms/{farm_id}", headers=auth(admin_token))
        assert resp.status_code == 200
        d = resp.get_json()
        assert len(d["batch_ids"]) == 1

    def test_get_nonexistent_farm_returns_404(self, client, admin_token):
        resp = client.get("/operations/farms/999999", headers=auth(admin_token))
        assert resp.status_code == 404

    def test_auditor_can_read_farms(self, client, auditor_token):
        """Req 2.5 — auditor can GET farms."""
        resp = client.get("/operations/farms", headers=auth(auditor_token))
        assert resp.status_code == 200


class TestFarmUpdate:
    def test_update_farm_returns_200(self, client, farm_manager_token):
        """Req 3.1 — successful update returns 200."""
        farm_id = create_farm(client, farm_manager_token, name="UpdateFarm1").get_json()["id"]
        resp = client.put(
            f"/operations/farms/{farm_id}",
            json={"location": "New Location"},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 200
        assert resp.get_json()["location"] == "New Location"

    def test_update_to_duplicate_name_returns_409(self, client, farm_manager_token):
        """Req 3.3 — updating to an existing name returns 409."""
        create_farm(client, farm_manager_token, name="ExistingFarm1")
        farm_id = create_farm(client, farm_manager_token, name="ToRenameFarm1").get_json()["id"]
        resp = client.put(
            f"/operations/farms/{farm_id}",
            json={"name": "ExistingFarm1"},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 409

    def test_auditor_cannot_update_farm(self, client, farm_manager_token, auditor_token):
        """Req 2.6 — auditor PUT returns 403."""
        farm_id = create_farm(client, farm_manager_token, name="AuditUpdateFarm").get_json()["id"]
        resp = client.put(
            f"/operations/farms/{farm_id}",
            json={"location": "X"},
            headers=auth(auditor_token),
        )
        assert resp.status_code == 403


class TestFarmDelete:
    def test_admin_can_delete_empty_farm(self, client, admin_token, farm_manager_token):
        """Req 3.1 — admin can delete a farm with no batches."""
        farm_id = create_farm(client, farm_manager_token, name="DeleteFarm1").get_json()["id"]
        resp = client.delete(f"/operations/farms/{farm_id}", headers=auth(admin_token))
        assert resp.status_code == 204

    def test_delete_farm_with_batches_returns_409(self, client, admin_token, farm_manager_token):
        """Req 3.5 — delete farm with batches returns 409."""
        farm_id = create_farm(client, farm_manager_token, name="BatchedFarm1").get_json()["id"]
        create_batch(client, farm_manager_token, farm_id, "TRK-DEL-001")
        resp = client.delete(f"/operations/farms/{farm_id}", headers=auth(admin_token))
        assert resp.status_code == 409
        assert resp.get_json()["error"] == "conflict"

    def test_non_admin_cannot_delete_farm(self, client, farm_manager_token):
        """Req 2.2 — farm manager cannot delete (admin-only)."""
        farm_id = create_farm(client, farm_manager_token, name="NoDeleteFarm1").get_json()["id"]
        resp = client.delete(f"/operations/farms/{farm_id}", headers=auth(farm_manager_token))
        assert resp.status_code == 403


# ===========================================================================
# FoodBatch CRUD
# ===========================================================================

class TestBatchCreate:
    def test_create_batch_returns_201(self, client, farm_manager_token):
        """Req 4.1, 4.2 — valid create returns 201 with all fields."""
        farm_id = create_farm(client, farm_manager_token, name="BatchCreateFarm1").get_json()["id"]
        resp = create_batch(client, farm_manager_token, farm_id, "TRK-NEW-001")
        assert resp.status_code == 201
        d = resp.get_json()
        assert d["tracking_id"] == "TRK-NEW-001"
        assert d["farm_id"] == farm_id
        assert "shipment_ids" in d

    def test_duplicate_tracking_id_returns_409(self, client, farm_manager_token):
        """Req 4.3 — duplicate tracking_id returns 409."""
        farm_id = create_farm(client, farm_manager_token, name="DupBatchFarm1").get_json()["id"]
        create_batch(client, farm_manager_token, farm_id, "TRK-DUP-001")
        resp = create_batch(client, farm_manager_token, farm_id, "TRK-DUP-001")
        assert resp.status_code == 409

    def test_missing_required_field_returns_400(self, client, farm_manager_token):
        """Req 4.2 — missing required field returns 400."""
        resp = client.post(
            "/operations/batches",
            json={"tracking_id": "TRK-MISS-001", "harvest_date": "2024-01-01"},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 400

    def test_invalid_harvest_date_returns_400(self, client, farm_manager_token):
        """Invalid date format returns 400."""
        farm_id = create_farm(client, farm_manager_token, name="BadDateFarm1").get_json()["id"]
        resp = client.post(
            "/operations/batches",
            json={
                "tracking_id": "TRK-DATE-001",
                "harvest_date": "not-a-date",
                "product_type": "Corn",
                "quantity": 50.0,
                "unit": "kg",
                "farm_id": farm_id,
            },
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 400

    def test_nonexistent_farm_ref_returns_400(self, client, farm_manager_token):
        """Req 4.2 — invalid farm_id reference returns 400."""
        resp = client.post(
            "/operations/batches",
            json={
                "tracking_id": "TRK-NOFARM-001",
                "harvest_date": "2024-06-01",
                "product_type": "Corn",
                "quantity": 50.0,
                "unit": "kg",
                "farm_id": 999999,
            },
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 400

    def test_auditor_cannot_create_batch(self, client, farm_manager_token, auditor_token):
        """Req 2.6 — auditor POST returns 403."""
        farm_id = create_farm(client, farm_manager_token, name="AuditBatchFarm1").get_json()["id"]
        resp = create_batch(client, auditor_token, farm_id, "TRK-AUD-001")
        assert resp.status_code == 403


class TestBatchRead:
    def test_list_batches_returns_200(self, client, admin_token):
        """Req 4.1 — list returns 200 and batches array."""
        resp = client.get("/operations/batches", headers=auth(admin_token))
        assert resp.status_code == 200
        assert "batches" in resp.get_json()

    def test_get_batch_by_id_includes_farm_and_shipments(self, client, admin_token, farm_manager_token):
        """Req 4.4 — GET by ID returns farm_id and shipment_ids."""
        farm_id = create_farm(client, farm_manager_token, name="ReadBatchFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-READB-001").get_json()["id"]
        resp = client.get(f"/operations/batches/{batch_id}", headers=auth(admin_token))
        assert resp.status_code == 200
        d = resp.get_json()
        assert d["farm_id"] == farm_id
        assert isinstance(d["shipment_ids"], list)

    def test_get_nonexistent_batch_returns_404(self, client, admin_token):
        resp = client.get("/operations/batches/999999", headers=auth(admin_token))
        assert resp.status_code == 404


class TestBatchUpdate:
    def test_update_batch_returns_200(self, client, farm_manager_token):
        """Req 4.1 — update returns 200 with changed fields."""
        farm_id = create_farm(client, farm_manager_token, name="UpdateBatchFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-UPD-001").get_json()["id"]
        resp = client.put(
            f"/operations/batches/{batch_id}",
            json={"product_type": "Barley", "quantity": 200.0},
            headers=auth(farm_manager_token),
        )
        assert resp.status_code == 200
        d = resp.get_json()
        assert d["product_type"] == "Barley"
        assert d["quantity"] == 200.0


class TestBatchDelete:
    def test_admin_can_delete_batch_without_shipments(self, client, admin_token, farm_manager_token):
        """Req 4.1 — admin can delete a batch with no shipments."""
        farm_id = create_farm(client, farm_manager_token, name="DelBatchFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-DELB-001").get_json()["id"]
        resp = client.delete(f"/operations/batches/{batch_id}", headers=auth(admin_token))
        assert resp.status_code == 204

    def test_delete_batch_with_shipments_returns_409(self, client, admin_token, farm_manager_token, logistics_token):
        """Req 4.5 — delete batch with shipments returns 409."""
        farm_id = create_farm(client, farm_manager_token, name="ShipBatchFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SHIP-001").get_json()["id"]
        # create a shipment linked to this batch
        client.post(
            "/operations/shipments",
            json={
                "carrier": "TestCo",
                "origin": "A",
                "destination": "B",
                "departure": "2024-06-01T10:00:00",
                "food_batch_id": batch_id,
            },
            headers=auth(logistics_token),
        )
        resp = client.delete(f"/operations/batches/{batch_id}", headers=auth(admin_token))
        assert resp.status_code == 409
        assert resp.get_json()["error"] == "conflict"

    def test_non_admin_cannot_delete_batch(self, client, farm_manager_token):
        """Req 2.2 — farm manager cannot delete (admin-only)."""
        farm_id = create_farm(client, farm_manager_token, name="NoDelBFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-NODL-001").get_json()["id"]
        resp = client.delete(f"/operations/batches/{batch_id}", headers=auth(farm_manager_token))
        assert resp.status_code == 403


# ===========================================================================
# Shipment CRUD  (Requirements 5.1 – 5.6)
# ===========================================================================

def create_shipment(client, token, batch_id, carrier="SpeedEx", origin="A", destination="B",
                    departure="2024-07-01T08:00:00"):
    return client.post(
        "/operations/shipments",
        json={
            "carrier": carrier,
            "origin": origin,
            "destination": destination,
            "departure": departure,
            "food_batch_id": batch_id,
        },
        headers=auth(token),
    )


class TestShipmentCreate:
    def test_create_shipment_returns_201(self, client, farm_manager_token, logistics_token):
        """Req 5.1, 5.2 — valid create returns 201 with default pending status."""
        farm_id = create_farm(client, farm_manager_token, name="ShipCreateFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SC-001").get_json()["id"]
        resp = create_shipment(client, logistics_token, batch_id)
        assert resp.status_code == 201
        d = resp.get_json()
        assert d["status"] == "pending"
        assert d["carrier"] == "SpeedEx"
        assert d["food_batch_id"] == batch_id
        assert isinstance(d["temperature_log"], list)

    def test_create_shipment_missing_carrier_returns_400(self, client, farm_manager_token, logistics_token):
        """Req 5.2 — missing required field returns 400."""
        farm_id = create_farm(client, farm_manager_token, name="ShipMissFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SMISS-001").get_json()["id"]
        resp = client.post(
            "/operations/shipments",
            json={"origin": "A", "destination": "B", "departure": "2024-07-01T08:00:00",
                  "food_batch_id": batch_id},
            headers=auth(logistics_token),
        )
        assert resp.status_code == 400

    def test_create_shipment_invalid_batch_returns_400(self, client, logistics_token):
        """Req 5.2 — nonexistent food_batch_id returns 400."""
        resp = create_shipment(client, logistics_token, batch_id=999999)
        assert resp.status_code == 400

    def test_auditor_cannot_create_shipment(self, client, farm_manager_token, auditor_token):
        """Req 2.6 — auditor POST returns 403."""
        farm_id = create_farm(client, farm_manager_token, name="ShipAuditFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SAUD-001").get_json()["id"]
        resp = create_shipment(client, auditor_token, batch_id)
        assert resp.status_code == 403

    def test_farm_manager_cannot_create_shipment(self, client, farm_manager_token):
        """Req 2.4 — farm manager cannot create shipments (logistics role required)."""
        farm_id = create_farm(client, farm_manager_token, name="ShipFMFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SFM-001").get_json()["id"]
        resp = create_shipment(client, farm_manager_token, batch_id)
        assert resp.status_code == 403


class TestShipmentRead:
    def test_list_shipments_returns_200(self, client, admin_token):
        """Req 5.1 — list returns 200 and shipments array."""
        resp = client.get("/operations/shipments", headers=auth(admin_token))
        assert resp.status_code == 200
        assert "shipments" in resp.get_json()

    def test_get_shipment_by_id_includes_temperature_log(
        self, client, admin_token, farm_manager_token, logistics_token
    ):
        """Req 5.6 — GET by ID includes full temperature_log."""
        farm_id = create_farm(client, farm_manager_token, name="ShipReadFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SR-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.get(f"/operations/shipments/{shipment_id}", headers=auth(admin_token))
        assert resp.status_code == 200
        d = resp.get_json()
        assert "temperature_log" in d

    def test_get_nonexistent_shipment_returns_404(self, client, admin_token):
        resp = client.get("/operations/shipments/999999", headers=auth(admin_token))
        assert resp.status_code == 404

    def test_auditor_can_read_shipments(self, client, auditor_token):
        """Req 2.5 — auditor can GET shipments."""
        resp = client.get("/operations/shipments", headers=auth(auditor_token))
        assert resp.status_code == 200


class TestShipmentUpdate:
    def test_update_status_to_valid_value_returns_200(
        self, client, farm_manager_token, logistics_token
    ):
        """Req 5.3 — valid status update returns 200."""
        farm_id = create_farm(client, farm_manager_token, name="ShipUpdFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SUPD-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": "in_transit"},
            headers=auth(logistics_token),
        )
        assert resp.status_code == 200
        assert resp.get_json()["status"] == "in_transit"

    def test_update_status_to_invalid_value_returns_400(
        self, client, farm_manager_token, logistics_token
    ):
        """Req 5.4 — invalid status value returns 400."""
        farm_id = create_farm(client, farm_manager_token, name="ShipBadStatFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SBAD-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": "flying"},
            headers=auth(logistics_token),
        )
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "bad_request"

    def test_temperature_log_stored_and_returned(
        self, client, farm_manager_token, logistics_token
    ):
        """Req 5.5, 5.6 — temperature log entries are stored and returned."""
        farm_id = create_farm(client, farm_manager_token, name="ShipTempFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-STEMP-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        entries = [
            {"timestamp": "2024-07-01T10:00:00", "temperature": 3.2},
            {"timestamp": "2024-07-01T12:00:00", "temperature": 4.1},
        ]
        client.put(
            f"/operations/shipments/{shipment_id}",
            json={"temperature_log": entries},
            headers=auth(logistics_token),
        )
        resp = client.get(f"/operations/shipments/{shipment_id}", headers=auth(logistics_token))
        assert resp.status_code == 200
        log = resp.get_json()["temperature_log"]
        assert len(log) == 2
        assert log[0]["temperature"] == 3.2

    def test_temperature_log_merges_on_subsequent_updates(
        self, client, farm_manager_token, logistics_token
    ):
        """Req 5.5 — successive PUT calls accumulate temperature log entries."""
        farm_id = create_farm(client, farm_manager_token, name="ShipMergeFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SMERGE-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        client.put(
            f"/operations/shipments/{shipment_id}",
            json={"temperature_log": [{"timestamp": "2024-07-01T10:00:00", "temperature": 2.0}]},
            headers=auth(logistics_token),
        )
        client.put(
            f"/operations/shipments/{shipment_id}",
            json={"temperature_log": [{"timestamp": "2024-07-01T14:00:00", "temperature": 5.0}]},
            headers=auth(logistics_token),
        )
        resp = client.get(f"/operations/shipments/{shipment_id}", headers=auth(logistics_token))
        log = resp.get_json()["temperature_log"]
        assert len(log) == 2

    def test_auditor_cannot_update_shipment(
        self, client, farm_manager_token, logistics_token, auditor_token
    ):
        """Req 2.6 — auditor PUT returns 403."""
        farm_id = create_farm(client, farm_manager_token, name="ShipAuditUpd1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SAUDU-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.put(
            f"/operations/shipments/{shipment_id}",
            json={"status": "delivered"},
            headers=auth(auditor_token),
        )
        assert resp.status_code == 403


class TestShipmentDelete:
    def test_admin_can_delete_shipment(
        self, client, admin_token, farm_manager_token, logistics_token
    ):
        """Req 5.1 — admin can delete a shipment."""
        farm_id = create_farm(client, farm_manager_token, name="ShipDelFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SDEL-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.delete(f"/operations/shipments/{shipment_id}", headers=auth(admin_token))
        assert resp.status_code == 204

    def test_non_admin_cannot_delete_shipment(
        self, client, farm_manager_token, logistics_token
    ):
        """Req 2.2 — logistics cannot delete (admin-only)."""
        farm_id = create_farm(client, farm_manager_token, name="ShipNoDelFarm1").get_json()["id"]
        batch_id = create_batch(client, farm_manager_token, farm_id, "TRK-SNODL-001").get_json()["id"]
        shipment_id = create_shipment(client, logistics_token, batch_id).get_json()["id"]
        resp = client.delete(f"/operations/shipments/{shipment_id}", headers=auth(logistics_token))
        assert resp.status_code == 403
