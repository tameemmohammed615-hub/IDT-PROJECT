"""Database models for EcoCampus."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash


db = SQLAlchemy()


class User(db.Model, UserMixin):
    """Application user with role-based access."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    zone_id = db.Column(db.Integer, db.ForeignKey("block.id"), nullable=True)

    def set_password(self, password):
        """Set a secure password hash."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify a password."""
        return check_password_hash(self.password_hash, password)


class Block(db.Model):
    """A campus block and its map location."""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    block_type = db.Column("type", db.String(20), nullable=False)
    zone = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    bins = db.relationship("Bin", backref="block", lazy=True)


class Bin(db.Model):
    """A smart waste bin."""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    block_id = db.Column(db.Integer, db.ForeignKey("block.id"), nullable=False)
    waste_type = db.Column(db.String(20), nullable=False)
    capacity_litres = db.Column(db.Float, nullable=False)
    fill_level = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default="OK")
    battery_pct = db.Column(db.Float, default=100)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    last_collected = db.Column(db.DateTime, nullable=True)
    full_since = db.Column(db.DateTime, nullable=True)
    demo_full = db.Column(db.Boolean, default=False, nullable=False)
    readings = db.relationship("SensorReading", backref="bin", cascade="all, delete-orphan")
    alerts = db.relationship("Alert", backref="bin", cascade="all, delete-orphan")


class SensorReading(db.Model):
    """Periodic reading captured by a bin sensor."""
    id = db.Column(db.Integer, primary_key=True)
    bin_id = db.Column(db.Integer, db.ForeignKey("bin.id"), nullable=False)
    fill_level = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class CollectionLog(db.Model):
    """A collection event performed by staff."""
    id = db.Column(db.Integer, primary_key=True)
    bin_id = db.Column(db.Integer, db.ForeignKey("bin.id"), nullable=False)
    staff_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    collected_at = db.Column(db.DateTime, default=datetime.utcnow)
    fill_before = db.Column(db.Float, nullable=False)
    weight_kg_estimate = db.Column(db.Float, nullable=False)
    bin = db.relationship("Bin")
    staff = db.relationship("User")


class Alert(db.Model):
    """A bin or sensor alert."""
    id = db.Column(db.Integer, primary_key=True)
    bin_id = db.Column(db.Integer, db.ForeignKey("bin.id"), nullable=False)
    type = db.Column(db.String(30), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved = db.Column(db.Boolean, default=False)


class Complaint(db.Model):
    """A public waste segregation complaint."""
    id = db.Column(db.Integer, primary_key=True)
    block_id = db.Column(db.Integer, db.ForeignKey("block.id"), nullable=False)
    bin_id = db.Column(db.Integer, db.ForeignKey("bin.id"), nullable=True)
    category = db.Column(db.String(30), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), default="OPEN")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    block = db.relationship("Block")
    bin = db.relationship("Bin")


class Edge(db.Model):
    """Directed/undirected campus road edge."""
    id = db.Column(db.Integer, primary_key=True)
    from_block_id = db.Column(db.Integer, db.ForeignKey("block.id"), nullable=False)
    to_block_id = db.Column(db.Integer, db.ForeignKey("block.id"), nullable=False)
    distance_m = db.Column(db.Float, nullable=False)
