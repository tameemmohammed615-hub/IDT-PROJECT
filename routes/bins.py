"""Bin and block API routes."""
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from models import db, Bin, Block, SensorReading, Alert
from algorithms.prediction import predict_fill

bins_bp = Blueprint("bins", __name__, url_prefix="/api")


def require_admin():
    """Return an error tuple if the current user is not an admin."""
    if not current_user.is_authenticated or current_user.role != "ADMIN":
        return jsonify({"error": "Administrator access required"}), 403
    return None


def bin_json(bin_obj):
    """Serialize a Bin with calculated prediction data."""
    since = datetime.utcnow() - timedelta(hours=24)
    readings = SensorReading.query.filter(SensorReading.bin_id == bin_obj.id,
                                          SensorReading.timestamp >= since).all()
    prediction = predict_fill(readings)
    return {
        "id": bin_obj.id, "code": bin_obj.code, "block_id": bin_obj.block_id,
        "block_name": bin_obj.block.name if bin_obj.block else None,
        "waste_type": bin_obj.waste_type, "capacity_litres": bin_obj.capacity_litres,
        "fill_level": round(bin_obj.fill_level, 1), "status": bin_obj.status,
        "battery_pct": round(bin_obj.battery_pct, 1),
        "last_updated": bin_obj.last_updated.isoformat() if bin_obj.last_updated else None,
        "last_collected": bin_obj.last_collected.isoformat() if bin_obj.last_collected else None,
        "fill_rate": prediction["fill_rate"],
        "hours_to_full": prediction["hours_to_full"]
    }


@bins_bp.get("/bins")
@login_required
def list_bins():
    """List bins with optional block, waste type, status and search filters."""
    query = Bin.query
    if request.args.get("block_id"):
        query = query.filter_by(block_id=int(request.args["block_id"]))
    if request.args.get("waste_type"):
        query = query.filter_by(waste_type=request.args["waste_type"].upper())
    if request.args.get("status"):
        query = query.filter_by(status=request.args["status"].upper())
    if request.args.get("search"):
        term = request.args["search"].lower()
        query = query.filter(db.func.lower(Bin.code).contains(term))
    return jsonify([bin_json(item) for item in query.all()])


@bins_bp.get("/bins/<int:bin_id>")
@login_required
def get_bin(bin_id):
    """Get one bin."""
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    return jsonify(bin_json(bin_obj))


@bins_bp.post("/bins")
@login_required
def create_bin():
    """Create a bin (admin only)."""
    denied = require_admin()
    if denied:
        return denied
    data = request.get_json(silent=True) or {}
    required = ("code", "block_id", "waste_type", "capacity_litres")
    if any(not data.get(field) for field in required):
        return jsonify({"error": "code, block_id, waste_type and capacity_litres are required"}), 400
    waste = str(data["waste_type"]).upper()
    if waste not in ("WET", "DRY", "RECYCLABLE", "E_WASTE"):
        return jsonify({"error": "Invalid waste_type"}), 400
    if Bin.query.filter_by(code=data["code"].strip()).first():
        return jsonify({"error": "Bin code already exists"}), 409
    if not db.session.get(Block, int(data["block_id"])):
        return jsonify({"error": "Block not found"}), 404
    bin_obj = Bin(code=data["code"].strip(), block_id=int(data["block_id"]),
                  waste_type=waste, capacity_litres=float(data["capacity_litres"]),
                  fill_level=float(data.get("fill_level", 0)),
                  battery_pct=float(data.get("battery_pct", 100)),
                  status="OK", last_updated=datetime.utcnow())
    db.session.add(bin_obj)
    db.session.commit()
    return jsonify(bin_json(bin_obj)), 201


@bins_bp.put("/bins/<int:bin_id>")
@login_required
def update_bin(bin_id):
    """Update a bin (admin only)."""
    denied = require_admin()
    if denied:
        return denied
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    data = request.get_json(silent=True) or {}
    if "code" in data:
        bin_obj.code = str(data["code"]).strip()
    if "block_id" in data:
        bin_obj.block_id = int(data["block_id"])
    if "waste_type" in data:
        bin_obj.waste_type = str(data["waste_type"]).upper()
    if "capacity_litres" in data:
        bin_obj.capacity_litres = float(data["capacity_litres"])
    if "fill_level" in data:
        bin_obj.fill_level = max(0, min(100, float(data["fill_level"])))
    if "battery_pct" in data:
        bin_obj.battery_pct = max(0, min(100, float(data["battery_pct"])))
    bin_obj.status = ("FULL" if bin_obj.fill_level >= 85 else
                      "WARNING" if bin_obj.fill_level >= 60 else "OK")
    bin_obj.last_updated = datetime.utcnow()
    db.session.commit()
    return jsonify(bin_json(bin_obj))


@bins_bp.delete("/bins/<int:bin_id>")
@login_required
def delete_bin(bin_id):
    """Delete a bin (admin only)."""
    denied = require_admin()
    if denied:
        return denied
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    db.session.delete(bin_obj)
    db.session.commit()
    return jsonify({"success": True})


@bins_bp.get("/bins/<int:bin_id>/history")
@login_required
def bin_history(bin_id):
    """Get bin sensor history."""
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    hours = max(1, min(168, int(request.args.get("hours", 24))))
    since = datetime.utcnow() - timedelta(hours=hours)
    readings = SensorReading.query.filter(SensorReading.bin_id == bin_id,
                                          SensorReading.timestamp >= since).order_by(SensorReading.timestamp).all()
    return jsonify([{"timestamp": r.timestamp.isoformat(), "fill_level": r.fill_level}
                    for r in readings])


@bins_bp.get("/blocks")
def blocks():
    """List campus blocks, depot and bin status for the public campus UI."""
    result = []
    for block in Block.query.all():
        worst = "OK"
        for bin_obj in block.bins:
            if bin_obj.status == "FULL":
                worst = "FULL"
                break
            if bin_obj.status == "WARNING" and worst != "FULL":
                worst = "WARNING"
        result.append({"id": block.id, "code": block.code, "name": block.name,
                       "type": block.block_type, "zone": block.zone,
                       "latitude": block.latitude, "longitude": block.longitude,
                       "worst_status": worst,
                       "bins": [bin_json(bin_obj) for bin_obj in block.bins]})
    return jsonify(result)
