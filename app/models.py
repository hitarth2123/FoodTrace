"""
app/models.py — SQLAlchemy ORM models for FoodTrace.

Covers: Role, User, TokenBlocklist, Farm, FoodBatch, Shipment.
"""

from datetime import datetime, timezone
from app import db, bcrypt

VALID_STATUSES = {"pending", "in_transit", "delivered", "cancelled"}


class Role(db.Model):
    """Named permission group assigned to a User."""

    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    users = db.relationship("User", back_populates="role", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class User(db.Model):
    """Authenticated platform user with an assigned Role."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    role = db.relationship("Role", back_populates="users")

    def set_password(self, password: str) -> None:
        """Hash and store the user's password using bcrypt.

        bcrypt has a hard limit of 72 bytes. Passwords are encoded to UTF-8
        and truncated to 72 bytes before hashing to ensure consistent behaviour
        with all Unicode input.
        """
        password_bytes = password.encode("utf-8")[:72]
        self.password_hash = bcrypt.generate_password_hash(password_bytes).decode("utf-8")

    def check_password(self, password: str) -> bool:
        """Return True if *password* matches the stored hash.

        Applies the same 72-byte UTF-8 truncation as set_password.
        """
        password_bytes = password.encode("utf-8")[:72]
        return bcrypt.check_password_hash(self.password_hash, password_bytes)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


class TokenBlocklist(db.Model):
    """Stores JTIs of revoked JWT tokens (logout support)."""

    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<TokenBlocklist {self.jti}>"


class Farm(db.Model):
    """Origin farm that produces food batches."""

    __tablename__ = "farms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    location = db.Column(db.String(255), nullable=False)
    owner_contact = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    batches = db.relationship("FoodBatch", back_populates="farm", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "owner_contact": self.owner_contact,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "batch_ids": [b.id for b in self.batches],
        }

    def __repr__(self) -> str:
        return f"<Farm {self.name}>"


class FoodBatch(db.Model):
    """Traceable food batch produced at a Farm."""

    __tablename__ = "food_batches"

    id = db.Column(db.Integer, primary_key=True)
    tracking_id = db.Column(db.String(64), unique=True, nullable=False)
    harvest_date = db.Column(db.Date, nullable=False)
    product_type = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    farm = db.relationship("Farm", back_populates="batches")
    shipments = db.relationship("Shipment", back_populates="food_batch", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "tracking_id": self.tracking_id,
            "harvest_date": self.harvest_date.isoformat() if self.harvest_date else None,
            "product_type": self.product_type,
            "quantity": self.quantity,
            "unit": self.unit,
            "farm_id": self.farm_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "shipment_ids": [s.id for s in self.shipments],
        }

    def __repr__(self) -> str:
        return f"<FoodBatch {self.tracking_id}>"


class Shipment(db.Model):
    """
    Logistics record linking a FoodBatch to transport details.

    temperature_log is a JSON array of
    {"timestamp": "<ISO 8601>", "temperature": <float>} entries.
    """

    __tablename__ = "shipments"

    id = db.Column(db.Integer, primary_key=True)
    carrier = db.Column(db.String(120), nullable=False)
    origin = db.Column(db.String(255), nullable=False)
    destination = db.Column(db.String(255), nullable=False)
    departure = db.Column(db.DateTime, nullable=False)
    arrival = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending")
    temperature_log = db.Column(db.JSON, nullable=True, default=list)
    food_batch_id = db.Column(db.Integer, db.ForeignKey("food_batches.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    food_batch = db.relationship("FoodBatch", back_populates="shipments")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "carrier": self.carrier,
            "origin": self.origin,
            "destination": self.destination,
            "departure": self.departure.isoformat() if self.departure else None,
            "arrival": self.arrival.isoformat() if self.arrival else None,
            "status": self.status,
            "temperature_log": self.temperature_log or [],
            "food_batch_id": self.food_batch_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<Shipment {self.id} — {self.status}>"
