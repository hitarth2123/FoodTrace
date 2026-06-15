"""
tests/unit/test_models.py — Unit tests for SQLAlchemy models.

Covers:
  - Role creation and uniqueness
  - User creation, password hashing, check_password
  - TokenBlocklist creation
  - Farm, FoodBatch, Shipment creation and to_dict() output
  - Relationship loading (batch_ids, shipment_ids)

Requirements: 1.6, 2.1, 3.1, 4.1, 5.1, 7.1
"""

import pytest
from datetime import date, datetime, timezone
from app import db as _db
from app.models import Role, User, TokenBlocklist, Farm, FoodBatch, Shipment, VALID_STATUSES


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _role(app, name: str) -> Role:
    with app.app_context():
        return Role.query.filter_by(name=name).first()


# ---------------------------------------------------------------------------
# Role tests
# ---------------------------------------------------------------------------

class TestRole:
    def test_four_seed_roles_exist(self, app):
        """The four canonical roles must be present after seeding (Req 2.1)."""
        with app.app_context():
            names = {r.name for r in Role.query.all()}
        assert {"system_admin", "farm_manager", "logistics", "auditor"}.issubset(names)

    def test_role_repr(self, app):
        with app.app_context():
            role = Role.query.filter_by(name="auditor").first()
        assert "auditor" in repr(role)


# ---------------------------------------------------------------------------
# User / password tests
# ---------------------------------------------------------------------------

class TestUser:
    def test_password_hash_not_plaintext(self, app):
        """Stored hash must never equal the plaintext password (Req 1.6)."""
        with app.app_context():
            role = Role.query.filter_by(name="logistics").first()
            user = User(username="hash_test", email="hash@test.io", role_id=role.id)
            user.set_password("SuperSecret99!")
            _db.session.add(user)
            _db.session.commit()

            assert user.password_hash != "SuperSecret99!"
            assert len(user.password_hash) > 20  # bcrypt hash is always long

            _db.session.delete(user)
            _db.session.commit()

    def test_check_password_correct(self, app):
        """check_password returns True for the correct password."""
        with app.app_context():
            role = Role.query.filter_by(name="auditor").first()
            user = User(username="cp_test", email="cp@test.io", role_id=role.id)
            user.set_password("CorrectHorse42!")
            _db.session.add(user)
            _db.session.commit()

            assert user.check_password("CorrectHorse42!") is True

            _db.session.delete(user)
            _db.session.commit()

    def test_check_password_wrong(self, app):
        """check_password returns False for an incorrect password."""
        with app.app_context():
            role = Role.query.filter_by(name="auditor").first()
            user = User(username="cp_wrong", email="cpw@test.io", role_id=role.id)
            user.set_password("CorrectHorse42!")
            _db.session.add(user)
            _db.session.commit()

            assert user.check_password("WrongPassword!") is False

            _db.session.delete(user)
            _db.session.commit()

    def test_user_repr(self, app, admin_user):
        with app.app_context():
            user = User.query.filter_by(username="admin").first()
        assert "admin" in repr(user)

    def test_user_is_active_default(self, app):
        """New users are active by default."""
        with app.app_context():
            role = Role.query.filter_by(name="farm_manager").first()
            user = User(username="active_test", email="at@test.io", role_id=role.id)
            user.set_password("Pass1234!")
            _db.session.add(user)
            _db.session.commit()

            assert user.is_active is True

            _db.session.delete(user)
            _db.session.commit()


# ---------------------------------------------------------------------------
# TokenBlocklist tests
# ---------------------------------------------------------------------------

class TestTokenBlocklist:
    def test_create_blocklist_entry(self, app):
        with app.app_context():
            entry = TokenBlocklist(jti="test-jti-1234")
            _db.session.add(entry)
            _db.session.commit()

            found = TokenBlocklist.query.filter_by(jti="test-jti-1234").first()
            assert found is not None
            assert found.jti == "test-jti-1234"

            _db.session.delete(found)
            _db.session.commit()


# ---------------------------------------------------------------------------
# Farm tests
# ---------------------------------------------------------------------------

class TestFarm:
    def test_farm_to_dict_fields(self, app):
        """to_dict() must include id, name, location, owner_contact, batch_ids (Req 3.4)."""
        with app.app_context():
            farm = Farm(name="Test Farm A", location="Ontario", owner_contact="alice@farm.io")
            _db.session.add(farm)
            _db.session.commit()

            d = farm.to_dict()
            assert d["name"] == "Test Farm A"
            assert d["location"] == "Ontario"
            assert d["owner_contact"] == "alice@farm.io"
            assert "batch_ids" in d
            assert isinstance(d["batch_ids"], list)

            _db.session.delete(farm)
            _db.session.commit()

    def test_farm_repr(self, app):
        with app.app_context():
            farm = Farm(name="ReprFarm", location="BC", owner_contact="x@x.io")
            _db.session.add(farm)
            _db.session.commit()
            assert "ReprFarm" in repr(farm)
            _db.session.delete(farm)
            _db.session.commit()


# ---------------------------------------------------------------------------
# FoodBatch tests
# ---------------------------------------------------------------------------

class TestFoodBatch:
    def test_food_batch_to_dict_fields(self, app):
        """to_dict() must include tracking_id, harvest_date, farm_id, shipment_ids (Req 4.4)."""
        with app.app_context():
            farm = Farm(name="Batch Farm", location="Alberta", owner_contact="b@farm.io")
            _db.session.add(farm)
            _db.session.flush()

            batch = FoodBatch(
                tracking_id="TRK-UNIT-001",
                harvest_date=date(2024, 6, 1),
                product_type="Wheat",
                quantity=100.0,
                unit="kg",
                farm_id=farm.id,
            )
            _db.session.add(batch)
            _db.session.commit()

            d = batch.to_dict()
            assert d["tracking_id"] == "TRK-UNIT-001"
            assert d["harvest_date"] == "2024-06-01"
            assert d["farm_id"] == farm.id
            assert "shipment_ids" in d

            _db.session.delete(batch)
            _db.session.delete(farm)
            _db.session.commit()


# ---------------------------------------------------------------------------
# Shipment tests
# ---------------------------------------------------------------------------

class TestShipment:
    def test_shipment_default_status(self, app):
        """New shipments must default to 'pending' status (Req 5.3)."""
        with app.app_context():
            farm = Farm(name="Ship Farm", location="MB", owner_contact="s@farm.io")
            _db.session.add(farm)
            _db.session.flush()

            batch = FoodBatch(
                tracking_id="TRK-SHP-001",
                harvest_date=date(2024, 7, 1),
                product_type="Corn",
                quantity=50.0,
                unit="kg",
                farm_id=farm.id,
            )
            _db.session.add(batch)
            _db.session.flush()

            shipment = Shipment(
                carrier="FastFreight",
                origin="Winnipeg",
                destination="Toronto",
                departure=datetime.now(timezone.utc),
                food_batch_id=batch.id,
            )
            _db.session.add(shipment)
            _db.session.commit()

            assert shipment.status == "pending"

            _db.session.delete(shipment)
            _db.session.delete(batch)
            _db.session.delete(farm)
            _db.session.commit()

    def test_shipment_to_dict_includes_temp_log(self, app):
        """to_dict() must include temperature_log (Req 5.6)."""
        with app.app_context():
            farm = Farm(name="TempFarm", location="SK", owner_contact="t@farm.io")
            _db.session.add(farm)
            _db.session.flush()

            batch = FoodBatch(
                tracking_id="TRK-TEMP-001",
                harvest_date=date(2024, 8, 1),
                product_type="Barley",
                quantity=75.0,
                unit="kg",
                farm_id=farm.id,
            )
            _db.session.add(batch)
            _db.session.flush()

            log = [{"timestamp": "2024-08-01T10:00:00Z", "temperature": 4.5}]
            shipment = Shipment(
                carrier="ColdChain Co.",
                origin="Saskatoon",
                destination="Vancouver",
                departure=datetime.now(timezone.utc),
                food_batch_id=batch.id,
                temperature_log=log,
            )
            _db.session.add(shipment)
            _db.session.commit()

            d = shipment.to_dict()
            assert d["temperature_log"] == log

            _db.session.delete(shipment)
            _db.session.delete(batch)
            _db.session.delete(farm)
            _db.session.commit()

    def test_valid_statuses_constant(self):
        """VALID_STATUSES must contain exactly the four required values (Req 5.3)."""
        assert VALID_STATUSES == {"pending", "in_transit", "delivered", "cancelled"}
