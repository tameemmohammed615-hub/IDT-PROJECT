"""Admin management API routes."""
from datetime import datetime
from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user
from models import db, Bin, Block, Edge, User

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def require_admin():
    """Check admin authorization."""
    if not current_user.is_authenticated or current_user.role != "ADMIN":
        return jsonify({"error": "Administrator access required"}), 403
    return None


@admin_bp.post("/simulate-fill/<int:bin_id>")
@login_required
def simulate_fill(bin_id):
    """Set a bin to 95% to demonstrate overflow alerts."""
    denied = require_admin()
    if denied:
        return denied
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    bin_obj.fill_level = 95
    bin_obj.status = "FULL"
    bin_obj.last_updated = datetime.utcnow()
    bin_obj.full_since = datetime.utcnow()
    bin_obj.demo_full = True
    db.session.commit()
    return jsonify({"success": True, "fill_level": 95})


@admin_bp.post("/sim-speed")
@login_required
def sim_speed():
    """Set sensor simulation speed."""
    denied = require_admin()
    if denied:
        return denied
    data = request.get_json(silent=True) or {}
    speed = int(data.get("speed", 1))
    if speed not in (1, 5, 20):
        return jsonify({"error": "Speed must be 1, 5 or 20"}), 400
    current_app.config["SIMULATION_SPEED"] = speed
    return jsonify({"success": True, "speed": speed})


@admin_bp.post("/reset")
@login_required
def reset_demo():
    """Reset all demo data to seed state."""
    denied = require_admin()
    if denied:
        return denied
    from seed import reset_demo_data
    reset_demo_data(current_app)
    current_app.config["SIMULATION_SPEED"] = 1
    return jsonify({"success": True})


@admin_bp.get("/blocks")
@login_required
def manage_blocks():
    """List blocks for admin CRUD."""
    denied = require_admin()
    if denied:
        return denied
    return jsonify([{"id": b.id, "code": b.code, "name": b.name,
                     "type": b.block_type, "zone": b.zone,
                     "latitude": b.latitude, "longitude": b.longitude}
                    for b in Block.query.filter(Block.block_type != "depot").all()])


@admin_bp.post("/blocks")
@login_required
def create_block():
    """Create a block."""
    denied = require_admin()
    if denied:
        return denied
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("zone"):
        return jsonify({"error": "name and zone are required"}), 400
    code = str(data.get("code") or data["name"][:3]).strip().upper()
    if Block.query.filter_by(code=code).first():
        return jsonify({"error": "Block code already exists"}), 409
    block = Block(code=code, name=data["name"].strip(),
                  block_type=str(data.get("type", "facility")).lower(),
                  zone=data["zone"].strip(),
                  latitude=float(data.get("latitude", 13.011)),
                  longitude=float(data.get("longitude", 77.5608)))
    db.session.add(block)
    db.session.commit()
    return jsonify({"id": block.id, "code": block.code, "name": block.name}), 201


@admin_bp.put("/blocks/<int:block_id>")
@login_required
def update_block(block_id):
    """Update a block."""
    denied = require_admin()
    if denied:
        return denied
    block = db.session.get(Block, block_id)
    if not block:
        return jsonify({"error": "Block not found"}), 404
    data = request.get_json(silent=True) or {}
    for field, attr in (("code", "code"), ("name", "name"), ("type", "block_type"),
                        ("zone", "zone"), ("latitude", "latitude"),
                        ("longitude", "longitude")):
        if field in data:
            setattr(block, attr, data[field])
    db.session.commit()
    return jsonify({"success": True})


@admin_bp.delete("/blocks/<int:block_id>")
@login_required
def delete_block(block_id):
    """Delete a block."""
    denied = require_admin()
    if denied:
        return denied
    block = db.session.get(Block, block_id)
    if not block:
        return jsonify({"error": "Block not found"}), 404
    if block.bins:
        return jsonify({"error": "Delete or move bins before deleting the block"}), 409
    db.session.delete(block)
    db.session.commit()
    return jsonify({"success": True})


@admin_bp.get("/edges")
@login_required
def list_edges():
    """List road graph edges."""
    denied = require_admin()
    if denied:
        return denied
    return jsonify([{"id": e.id, "from_block_id": e.from_block_id,
                     "to_block_id": e.to_block_id, "distance_m": e.distance_m}
                    for e in Edge.query.all()])


@admin_bp.post("/edges")
@login_required
def create_edge():
    """Create a road graph edge."""
    denied = require_admin()
    if denied:
        return denied
    data = request.get_json(silent=True) or {}
    if not data.get("from_block_id") or not data.get("to_block_id"):
        return jsonify({"error": "Both block IDs are required"}), 400
    distance = float(data.get("distance_m", 0))
    if distance <= 0:
        return jsonify({"error": "distance_m must be positive"}), 400
    edge = Edge(from_block_id=int(data["from_block_id"]),
                to_block_id=int(data["to_block_id"]), distance_m=distance)
    db.session.add(edge)
    db.session.commit()
    return jsonify({"id": edge.id, "success": True}), 201


@admin_bp.delete("/edges/<int:edge_id>")
@login_required
def delete_edge(edge_id):
    """Delete a road graph edge."""
    denied = require_admin()
    if denied:
        return denied
    edge = db.session.get(Edge, edge_id)
    if not edge:
        return jsonify({"error": "Edge not found"}), 404
    db.session.delete(edge)
    db.session.commit()
    return jsonify({"success": True})


@admin_bp.get("/users")
@login_required
def list_users():
    """List staff and admins."""
    denied = require_admin()
    if denied:
        return denied
    return jsonify([{"id": u.id, "name": u.name, "email": u.email,
                     "role": u.role, "zone_id": u.zone_id}
                    for u in User.query.all()])


@admin_bp.post("/users")
@login_required
def create_user():
    """Create a staff or admin user."""
    denied = require_admin()
    if denied:
        return denied
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("email") or not data.get("password"):
        return jsonify({"error": "name, email and password are required"}), 400
    role = str(data.get("role", "STAFF")).upper()
    if role not in ("ADMIN", "STAFF"):
        return jsonify({"error": "Role must be ADMIN or STAFF"}), 400
    email = data["email"].strip().lower()
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409
    user = User(name=data["name"].strip(), email=email, role=role,
                zone_id=int(data["zone_id"]) if data.get("zone_id") else None)
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()
    return jsonify({"id": user.id, "name": user.name, "email": user.email,
                    "role": user.role}), 201
