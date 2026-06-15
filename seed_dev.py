"""
seed_dev.py — Seed roles, users, farms, batches, and shipments for local development.

Usage:
    python3.12 seed_dev.py
"""

from datetime import date, datetime, timezone
from app import create_app, db
from app.models import Role, User, Farm, FoodBatch, Shipment

app = create_app("development")

with app.app_context():
    # ── Roles ──────────────────────────────────────────────────────────────
    roles_data = [
        ("system_admin", "Full platform access"),
        ("farm_manager", "Manage farms and food batches"),
        ("logistics",    "Manage shipments"),
        ("auditor",      "Read-only access"),
    ]
    for name, desc in roles_data:
        if not Role.query.filter_by(name=name).first():
            db.session.add(Role(name=name, description=desc))
    db.session.commit()
    print("✓ Roles seeded.")

    # ── Users ──────────────────────────────────────────────────────────────
    users_data = [
        ("admin",   "admin@foodtrace.io",    "Admin1234!",  "system_admin"),
        ("farmgr",  "farm@foodtrace.io",     "Farm1234!",   "farm_manager"),
        ("logist",  "logistics@foodtrace.io","Logi1234!",   "logistics"),
        ("auditor", "auditor@foodtrace.io",  "Audi1234!",   "auditor"),
    ]
    for username, email, password, role_name in users_data:
        if not User.query.filter_by(username=username).first():
            role = Role.query.filter_by(name=role_name).first()
            user = User(username=username, email=email, role_id=role.id)
            user.set_password(password)
            db.session.add(user)
            print(f"  Created user: {username} / {password}  [{role_name}]")
        else:
            print(f"  User '{username}' already exists, skipping.")
    db.session.commit()
    print("✓ Users seeded.")

    # ── Farms ──────────────────────────────────────────────────────────────
    farms_data = [
        ("Green Valley Organics",  "Napa Valley, CA",      "gvo@greenvalley.io"),
        ("Sunrise Grain Co.",      "Kansas City, KS",      "info@sunrisegrain.io"),
        ("Blue Ridge Produce",     "Asheville, NC",        "blueridge@produce.io"),
        ("Prairie Wind Farms",     "Ames, IA",             "pw@prairiewind.io"),
        ("Pacific Coast Growers",  "Salinas, CA",          "pcg@pacificcoast.io"),
    ]
    farm_objs = []
    for name, location, contact in farms_data:
        farm = Farm.query.filter_by(name=name).first()
        if not farm:
            farm = Farm(name=name, location=location, owner_contact=contact)
            db.session.add(farm)
            db.session.flush()
            print(f"  Created farm: {name}")
        farm_objs.append(farm)
    db.session.commit()
    print("✓ Farms seeded.")

    # ── FoodBatches ────────────────────────────────────────────────────────
    batches_data = [
        # 2024 batches
        ("TRK-2024-001", date(2024, 3, 10), "Organic Tomatoes",  500.0, "kg",  0),
        ("TRK-2024-002", date(2024, 4, 5),  "Winter Wheat",     2000.0, "kg",  1),
        ("TRK-2024-003", date(2024, 4, 18), "Baby Spinach",      120.0, "kg",  2),
        ("TRK-2024-004", date(2024, 5, 2),  "Yellow Corn",      3500.0, "kg",  3),
        ("TRK-2024-005", date(2024, 5, 20), "Iceberg Lettuce",   800.0, "kg",  4),
        ("TRK-2024-006", date(2024, 6, 1),  "Heirloom Carrots",  250.0, "kg",  0),
        ("TRK-2024-007", date(2024, 6, 15), "Hard Red Wheat",   1800.0, "kg",  1),
        ("TRK-2024-008", date(2024, 7, 4),  "Roma Tomatoes",     600.0, "kg",  2),
        # 2026 batches
        ("TRK-2026-001", date(2026, 1, 12), "Greenhouse Peppers",  300.0, "kg",  0),
        ("TRK-2026-002", date(2026, 1, 28), "Spring Barley",      1500.0, "kg",  1),
        ("TRK-2026-003", date(2026, 2, 10), "Kale Mix",            180.0, "kg",  2),
        ("TRK-2026-004", date(2026, 2, 22), "Sweet Corn",         2800.0, "kg",  3),
        ("TRK-2026-005", date(2026, 3, 5),  "Romaine Lettuce",     950.0, "kg",  4),
        ("TRK-2026-006", date(2026, 3, 18), "Cherry Tomatoes",     420.0, "kg",  0),
        ("TRK-2026-007", date(2026, 4, 2),  "Soft Red Wheat",     2200.0, "kg",  1),
        ("TRK-2026-008", date(2026, 4, 15), "Zucchini",            340.0, "kg",  2),
        ("TRK-2026-009", date(2026, 5, 1),  "Sunflower Seeds",    1100.0, "kg",  3),
        ("TRK-2026-010", date(2026, 5, 20), "Strawberries",        220.0, "kg",  4),
        ("TRK-2026-011", date(2026, 6, 3),  "Heirloom Beets",      175.0, "kg",  0),
        ("TRK-2026-012", date(2026, 6, 14), "Oats",               1900.0, "kg",  1),
    ]
    batch_objs = []
    for tid, hdate, product, qty, unit, farm_idx in batches_data:
        batch = FoodBatch.query.filter_by(tracking_id=tid).first()
        if not batch:
            batch = FoodBatch(
                tracking_id=tid,
                harvest_date=hdate,
                product_type=product,
                quantity=qty,
                unit=unit,
                farm_id=farm_objs[farm_idx].id,
            )
            db.session.add(batch)
            db.session.flush()
            print(f"  Created batch: {tid}  ({product})")
        batch_objs.append(batch)
    db.session.commit()
    print("✓ Food batches seeded.")

    # ── Shipments ──────────────────────────────────────────────────────────
    def dt(s):
        return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

    shipments_data = [
        # 2024 shipments
        (0, "FreshFleet Logistics", "Napa Valley, CA",  "Los Angeles, CA",
         dt("2024-03-15T06:00:00"), dt("2024-03-16T14:00:00"), "delivered",
         [{"timestamp":"2024-03-15T08:00:00","temperature":4.2},
          {"timestamp":"2024-03-15T14:00:00","temperature":3.8},
          {"timestamp":"2024-03-16T08:00:00","temperature":4.5}]),

        (1, "MidWest Freight",      "Kansas City, KS",  "Chicago, IL",
         dt("2024-04-10T07:00:00"), dt("2024-04-11T18:00:00"), "delivered",
         [{"timestamp":"2024-04-10T10:00:00","temperature":6.0},
          {"timestamp":"2024-04-10T18:00:00","temperature":5.5}]),

        (2, "Blue Ridge Transport", "Asheville, NC",    "Atlanta, GA",
         dt("2024-04-22T09:00:00"), None, "in_transit",
         [{"timestamp":"2024-04-22T11:00:00","temperature":3.1}]),

        (3, "Prairie Express",      "Ames, IA",         "Minneapolis, MN",
         dt("2024-05-05T05:30:00"), None, "in_transit",
         []),

        (4, "Pacific Chill Lines",  "Salinas, CA",      "San Francisco, CA",
         dt("2024-05-25T04:00:00"), dt("2024-05-25T10:00:00"), "delivered",
         [{"timestamp":"2024-05-25T06:00:00","temperature":2.9},
          {"timestamp":"2024-05-25T09:00:00","temperature":3.2}]),

        (5, "FreshFleet Logistics", "Napa Valley, CA",  "Seattle, WA",
         dt("2024-06-05T06:00:00"), None, "pending",
         []),

        (6, "MidWest Freight",      "Kansas City, KS",  "Denver, CO",
         dt("2024-06-20T08:00:00"), None, "pending",
         []),

        (7, "Blue Ridge Transport", "Asheville, NC",    "Charlotte, NC",
         dt("2024-07-08T10:00:00"), None, "cancelled",
         []),

        # 2026 shipments
        (8,  "FreshFleet Logistics", "Napa Valley, CA",   "Portland, OR",
         dt("2026-01-18T06:00:00"), dt("2026-01-20T15:00:00"), "delivered",
         [{"timestamp":"2026-01-18T08:00:00","temperature":3.5},
          {"timestamp":"2026-01-19T08:00:00","temperature":3.8},
          {"timestamp":"2026-01-20T08:00:00","temperature":4.0}]),

        (9,  "MidWest Freight",      "Kansas City, KS",   "St. Louis, MO",
         dt("2026-02-03T07:00:00"), dt("2026-02-04T12:00:00"), "delivered",
         [{"timestamp":"2026-02-03T10:00:00","temperature":5.2},
          {"timestamp":"2026-02-04T08:00:00","temperature":4.9}]),

        (10, "Blue Ridge Transport", "Asheville, NC",     "Nashville, TN",
         dt("2026-02-15T09:00:00"), None, "in_transit",
         [{"timestamp":"2026-02-15T12:00:00","temperature":2.8}]),

        (11, "Prairie Express",      "Ames, IA",          "Kansas City, MO",
         dt("2026-03-01T05:30:00"), None, "in_transit",
         [{"timestamp":"2026-03-01T09:00:00","temperature":6.1}]),

        (12, "Pacific Chill Lines",  "Salinas, CA",       "Phoenix, AZ",
         dt("2026-03-10T04:00:00"), dt("2026-03-11T16:00:00"), "delivered",
         [{"timestamp":"2026-03-10T07:00:00","temperature":3.0},
          {"timestamp":"2026-03-10T14:00:00","temperature":3.4},
          {"timestamp":"2026-03-11T08:00:00","temperature":2.7}]),

        (13, "FreshFleet Logistics", "Napa Valley, CA",   "San Diego, CA",
         dt("2026-03-22T06:00:00"), None, "pending",
         []),

        (14, "MidWest Freight",      "Kansas City, KS",   "Omaha, NE",
         dt("2026-04-08T08:00:00"), None, "pending",
         []),

        (15, "Blue Ridge Transport", "Asheville, NC",     "Raleigh, NC",
         dt("2026-04-20T10:00:00"), None, "pending",
         []),

        (16, "Pacific Chill Lines",  "Salinas, CA",       "Las Vegas, NV",
         dt("2026-05-05T04:00:00"), dt("2026-05-06T09:00:00"), "delivered",
         [{"timestamp":"2026-05-05T06:00:00","temperature":2.5},
          {"timestamp":"2026-05-05T16:00:00","temperature":2.8}]),

        (17, "Prairie Express",      "Ames, IA",          "Des Moines, IA",
         dt("2026-05-25T06:00:00"), None, "cancelled",
         []),

        (18, "FreshFleet Logistics", "Napa Valley, CA",   "Sacramento, CA",
         dt("2026-06-07T07:00:00"), None, "in_transit",
         [{"timestamp":"2026-06-07T10:00:00","temperature":3.3}]),

        (19, "MidWest Freight",      "Kansas City, KS",   "Indianapolis, IN",
         dt("2026-06-15T08:00:00"), None, "pending",
         []),
    ]

    for batch_idx, carrier, origin, dest, departure, arrival, status, temp_log in shipments_data:
        batch = batch_objs[batch_idx]
        # avoid duplicates by checking carrier + batch
        existing = Shipment.query.filter_by(carrier=carrier, food_batch_id=batch.id).first()
        if not existing:
            shipment = Shipment(
                carrier=carrier,
                origin=origin,
                destination=dest,
                departure=departure,
                arrival=arrival,
                status=status,
                temperature_log=temp_log,
                food_batch_id=batch.id,
            )
            db.session.add(shipment)
            print(f"  Created shipment: {carrier}  {origin} → {dest}  [{status}]")
    db.session.commit()
    print("✓ Shipments seeded.")

    print("\nAll done! Login credentials:")
    print("  admin   / Admin1234!  (system_admin)")
    print("  farmgr  / Farm1234!   (farm_manager)")
    print("  logist  / Logi1234!   (logistics)")
    print("  auditor / Audi1234!   (auditor)")
