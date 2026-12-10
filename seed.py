"""REVA University demo data and graph seeding."""
from datetime import datetime, timedelta
import math
import random

from campus_config import BLOCKS, CAMPUS_BLOCKS, DEPOT
from models import (db, User, Block, Bin, SensorReading, CollectionLog,
                    Alert, Complaint, Edge)
from simulator import hourly_fill_rate


ROAD_LINKS = [
    ("DEPOT", "BH1"), ("DEPOT", "GH1"),
    ("CVR", "SMV"), ("SMV", "SVB"), ("SVB", "SCI"), ("SCI", "ADM"),
    ("CVR", "LIB"), ("SMV", "LIB"), ("SVB", "LIB"), ("SCI", "LIB"),
    ("ADM", "LIB"), ("LIB", "SPF"),
    ("CVR", "BH1"), ("BH1", "BH2"), ("BH2", "BH3"), ("BH3", "BH4"),
    ("BH4", "FC"), ("BH4", "MESS"), ("FC", "MESS"),
    ("CVR", "GH1"), ("GH1", "GH2"), ("GH2", "GH3"), ("GH3", "GH4"),
]


def haversine_distance_m(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in metres between two coordinates."""
    earth_radius_m = 6371000
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    delta_lat = lat2 - lat1
    delta_lon = math.radians(lon2 - lon1)
    hav = (math.sin(delta_lat / 2) ** 2 +
           math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2)
    return 2 * earth_radius_m * math.asin(math.sqrt(hav))


def reset_demo_data(app):
    """Drop and recreate all tables and REVA demo data."""
    with app.app_context():
        db.drop_all()
        db.create_all()
        sync_campus_blocks(app)
        seed_demo_data(app, force=True)


def ensure_demo_users():
    """Create or repair the fixed demo accounts with hashed passwords."""
    depot_block = Block.query.filter_by(code="CVR").first()
    accounts = (
        ("REVA Eco Admin", "admin@eco.com", "admin123", "ADMIN", None),
        ("REVA Collection Staff", "staff@eco.com", "staff123", "STAFF",
         depot_block.id if depot_block else None),
    )
    for name, email, password, role, zone_id in accounts:
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(email=email)
        user.name = name
        user.role = role
        user.zone_id = zone_id
        user.set_password(password)
        db.session.add(user)
    db.session.commit()


def sync_campus_blocks(app):
    """Apply configured campus names, types and coordinates to existing rows."""
    with app.app_context():
        for item in BLOCKS:
            block = Block.query.filter_by(code=item["code"]).first()
            if block is None:
                block = Block(code=item["code"], name=item["name"],
                              block_type=item["type"], zone=item["type"].title(),
                              latitude=item["latitude"], longitude=item["longitude"])
                db.session.add(block)
            else:
                block.name = item["name"]
                block.block_type = item["type"]
                block.zone = item["type"].title()
                block.latitude = item["latitude"]
                block.longitude = item["longitude"]
        db.session.flush()
        db.session.query(Edge).delete(synchronize_session=False)
        block_by_code = {block.code: block for block in Block.query.all()}
        for start_code, end_code in ROAD_LINKS:
            start = block_by_code[start_code]
            end = block_by_code[end_code]
            distance = haversine_distance_m(start.latitude, start.longitude,
                                            end.latitude, end.longitude)
            db.session.add(Edge(from_block_id=start.id, to_block_id=end.id,
                                distance_m=distance))
            db.session.add(Edge(from_block_id=end.id, to_block_id=start.id,
                                distance_m=distance))
        db.session.commit()


def _initial_fill_levels(count):
    """Return a believable distribution: 34 low, 19 medium, 3 full."""
    levels = ([random.uniform(10, 50) for _ in range(34)] +
              [random.uniform(50, 80) for _ in range(19)] +
              [random.uniform(86, 93) for _ in range(3)])
    random.shuffle(levels)
    return levels[:count]


def _bin_specs():
    """Build the requested per-block bin inventory and capacities."""
    specs = []
    for block in CAMPUS_BLOCKS:
        code = block["code"]
        if code in ("FC", "MESS"):
            capacity = 120
            specs.extend([
                (code, "WET", f"{code}-W1", capacity),
                (code, "WET", f"{code}-W2", capacity),
                (code, "DRY", f"{code}-D1", 100),
                (code, "RECYCLABLE", f"{code}-R1", 100),
            ])
        else:
            wet_capacity = 70 if block["type"] not in ("food",) else 120
            specs.extend([
                (code, "WET", f"{code}-W1", wet_capacity),
                (code, "DRY", f"{code}-D1", 70),
                (code, "RECYCLABLE", f"{code}-R1", 80),
            ])
        if code in ("ADM", "LIB", "SCI"):
            specs.append((code, "E_WASTE", f"{code}-E1", 60))
    return specs


def _seed_history(bin_obj, current_fill, now):
    """Create seven days of hourly readings following each block's daily pattern."""
    fill_rate = max(1.0, hourly_fill_rate(bin_obj, 12.0, 1))
    levels = {}
    cumulative = 0.0
    for hours_ago in range(168, 0, -1):
        local_time = now + timedelta(hours=5, minutes=30) - timedelta(hours=hours_ago)
        rate = hourly_fill_rate(bin_obj, local_time.hour + local_time.minute / 60,
                                local_time.weekday())
        cumulative += rate * random.uniform(0.78, 1.18)
        # A collection/reset roughly once per day makes the history non-linear.
        if hours_ago % random.randint(20, 32) == 0:
            cumulative = min(cumulative, current_fill - random.uniform(12, 35))
        value = max(1, min(98, current_fill - cumulative))
        levels[hours_ago] = round(value, 1)

    # Keep the most recent day steadily rising so regression gives a useful ETA.
    recent_rate = max(1.2, min(fill_rate, (current_fill - 4) / 20))
    for hours_ago in range(24, 0, -1):
        levels[hours_ago] = round(max(2, current_fill - recent_rate * hours_ago), 1)
    for hours_ago in range(168, 0, -1):
        stamp = now - timedelta(hours=hours_ago)
        db.session.add(SensorReading(bin_id=bin_obj.id,
                                     fill_level=levels[hours_ago],
                                     timestamp=stamp))
    db.session.add(SensorReading(bin_id=bin_obj.id, fill_level=current_fill, timestamp=now))


def seed_demo_data(app, force=False):
    """Seed REVA University blocks, bins, history, road graph and demo records."""
    with app.app_context():
        ensure_demo_users()
        if not force and Bin.query.first():
            return

        random.seed(2026)
        for item in BLOCKS:
            if not Block.query.filter_by(code=item["code"]).first():
                db.session.add(Block(
                    code=item["code"], name=item["name"], block_type=item["type"],
                    zone=item["type"].title(), latitude=item["latitude"],
                    longitude=item["longitude"]))
        db.session.flush()
        block_by_code = {block.code: block for block in Block.query.all()}

        admin = User.query.filter_by(email="admin@eco.com").first()
        staff = User.query.filter_by(email="staff@eco.com").first()

        specs = _bin_specs()
        fills = _initial_fill_levels(len(specs))
        now = datetime.utcnow()
        bins = []
        for index, (block_code, waste_type, bin_code, capacity) in enumerate(specs):
            fill = round(fills[index], 1)
            block = block_by_code[block_code]
            bin_obj = Bin(
                code=bin_code, block_id=block.id, waste_type=waste_type,
                capacity_litres=capacity, fill_level=fill,
                status="FULL" if fill >= 85 else ("WARNING" if fill >= 60 else "OK"),
                battery_pct=random.uniform(65, 100), last_updated=now,
                full_since=now if fill >= 85 else None, demo_full=False)
            db.session.add(bin_obj)
            db.session.flush()
            bins.append(bin_obj)
            _seed_history(bin_obj, fill, now)

        for index in range(8):
            bin_obj = bins[index * 6]
            db.session.add(CollectionLog(
                bin_id=bin_obj.id, staff_id=staff.id,
                collected_at=now - timedelta(hours=index * 11),
                fill_before=random.uniform(60, 92),
                weight_kg_estimate=random.uniform(4, 17)))

        full_bins = [bin_obj for bin_obj in bins if bin_obj.fill_level >= 85]
        for index, bin_obj in enumerate(full_bins):
            db.session.add(Alert(
                bin_id=bin_obj.id, type="OVERFLOW",
                message=f"{bin_obj.code} is full and requires collection",
                created_at=now - timedelta(minutes=5 + index),
                resolved=False))
        resolved_bins = [bin_obj for bin_obj in bins if bin_obj not in full_bins][:3]
        for index, bin_obj in enumerate(resolved_bins):
            db.session.add(Alert(
                bin_id=bin_obj.id, type="OVERFLOW",
                message=f"{bin_obj.code} was collected after an overflow alert",
                created_at=now - timedelta(days=1, hours=index),
                resolved=True))

        db.session.add_all([
            Complaint(block_id=block_by_code["FC"].id, category="WRONG_SEGREGATION",
                      description="Food packaging and wet waste were mixed near the Food Court.",
                      status="OPEN"),
            Complaint(block_id=block_by_code["BH4"].id, category="DAMAGED_BIN",
                      description="A bin lid near Boys Hostel 4 needs attention.",
                      status="IN_PROGRESS"),
            Complaint(block_id=block_by_code["LIB"].id, category="OVERFLOW",
                      description="Please check the public bins beside the Library entrance.",
                      status="OPEN"),
        ])
        db.session.commit()
