"""Collection and route API routes."""
from datetime import datetime
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from models import db, Bin, Block, Edge, Alert, CollectionLog
from algorithms.graph import build_adjacency
from algorithms.routing import plan_route
from campus_config import DEPOT as DEPOT_CONFIG

collection_bp = Blueprint("collection", __name__, url_prefix="/api")


@collection_bp.get("/route")
@login_required
def route_api():
    """Generate nearest-neighbour and 2-opt optimized route."""
    threshold = max(0, min(100, int(request.args.get("threshold", 70))))
    edges = Edge.query.all()
    graph = build_adjacency(edges)
    urgent = Bin.query.filter(Bin.fill_level >= threshold).all()
    depot = Block.query.filter_by(code=DEPOT_CONFIG["code"]).first()
    if depot is None:
        return jsonify({"error": "Waste Collection Depot is not configured"}), 503
    route = plan_route(graph, Block.query.all(), urgent, depot_id=depot.id,
                       threshold=threshold)
    return jsonify(route)


@collection_bp.post("/collect/<int:bin_id>")
@login_required
def collect_bin(bin_id):
    """Mark a bin collected (staff or admin)."""
    if current_user.role not in ("STAFF", "ADMIN"):
        return jsonify({"error": "Staff or administrator access required"}), 403
    bin_obj = db.session.get(Bin, bin_id)
    if not bin_obj:
        return jsonify({"error": "Bin not found"}), 404
    fill_before = bin_obj.fill_level
    weight = round((fill_before / 100) * bin_obj.capacity_litres * 0.018, 2)
    bin_obj.fill_level = 0
    bin_obj.status = "OK"
    bin_obj.last_collected = datetime.utcnow()
    bin_obj.last_updated = datetime.utcnow()
    bin_obj.full_since = None
    bin_obj.demo_full = False
    db.session.add(CollectionLog(bin_id=bin_obj.id, staff_id=current_user.id,
                                 collected_at=datetime.utcnow(),
                                 fill_before=fill_before, weight_kg_estimate=weight))
    Alert.query.filter_by(bin_id=bin_obj.id, type="OVERFLOW", resolved=False).update({"resolved": True})
    db.session.commit()
    return jsonify({"success": True, "fill_before": round(fill_before, 1),
                    "weight_kg_estimate": weight})


@collection_bp.get("/alerts")
@login_required
def alerts():
    """List alerts with optional type/resolved filters."""
    query = Alert.query
    alert_type = request.args.get("type")
    if alert_type:
        query = query.filter_by(type=alert_type.upper())
    resolved = request.args.get("resolved")
    if resolved is not None:
        query = query.filter_by(resolved=resolved.lower() == "true")
    items = query.order_by(Alert.created_at.desc()).all()
    return jsonify([{"id": item.id, "bin_id": item.bin_id,
                     "bin_code": item.bin.code if item.bin else None,
                     "type": item.type, "message": item.message,
                     "created_at": item.created_at.isoformat(),
                     "resolved": item.resolved} for item in items])


@collection_bp.post("/alerts/<int:alert_id>/resolve")
@login_required
def resolve_alert(alert_id):
    """Resolve an alert."""
    alert = db.session.get(Alert, alert_id)
    if not alert:
        return jsonify({"error": "Alert not found"}), 404
    alert.resolved = True
    db.session.commit()
    return jsonify({"success": True})
