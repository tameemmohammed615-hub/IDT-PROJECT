"""Analytics API routes."""
from collections import defaultdict
from datetime import datetime, timedelta
from flask import Blueprint, jsonify
from flask_login import login_required
from models import db, Bin, Block, Alert, CollectionLog, SensorReading

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


@analytics_bp.get("/summary")
@login_required
def summary():
    """Get campus KPI summary."""
    bins = Bin.query.all()
    today = datetime.utcnow().date()
    start = datetime.combine(today, datetime.min.time())
    logs = CollectionLog.query.filter(CollectionLog.collected_at >= start).all()
    total_weight = sum(log.weight_kg_estimate for log in logs)
    return jsonify({
        "total_bins": len(bins),
        "avg_fill": round(sum(b.fill_level for b in bins) / len(bins), 1) if bins else 0,
        "full_bins": sum(b.fill_level >= 85 for b in bins),
        "alerts_open": Alert.query.filter_by(resolved=False).count(),
        "waste_collected_today": round(total_weight, 2)
    })


@analytics_bp.get("/by-block")
@login_required
def by_block():
    """Average fill and bin count by block."""
    result = []
    for block in Block.query.filter(Block.block_type != "depot").all():
        values = [b.fill_level for b in block.bins]
        result.append({"name": block.name,
                       "avg_fill": round(sum(values) / len(values), 1) if values else 0,
                       "bin_count": len(values)})
    return jsonify(result)


@analytics_bp.get("/by-type")
@login_required
def by_type():
    """Waste volume estimate by waste type."""
    result = []
    for waste_type in ("WET", "DRY", "RECYCLABLE", "E_WASTE"):
        bins = Bin.query.filter_by(waste_type=waste_type).all()
        litres = sum(b.fill_level / 100 * b.capacity_litres for b in bins)
        result.append({"waste_type": waste_type, "litres": round(litres, 1)})
    return jsonify(result)


@analytics_bp.get("/hourly-pattern")
@login_required
def hourly_pattern():
    """Build a 7-day x 24-hour fill heatmap from recent readings."""
    since = datetime.utcnow() - timedelta(days=7)
    readings = SensorReading.query.filter(SensorReading.timestamp >= since).all()
    groups = defaultdict(list)
    for reading in readings:
        key = (reading.timestamp.weekday(), reading.timestamp.hour)
        groups[key].append(reading.fill_level)
    labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    rows = []
    for day in range(7):
        values = [round(sum(groups[(day, hour)]) / len(groups[(day, hour)]), 1)
                  if groups[(day, hour)] else 0 for hour in range(24)]
        rows.append({"day": labels[day], "values": values})
    return jsonify(rows)


@analytics_bp.get("/weekly-trend")
@login_required
def weekly_trend():
    """Average fill trend over the last seven days."""
    result = []
    for days_ago in range(6, -1, -1):
        day = datetime.utcnow().date() - timedelta(days=days_ago)
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)
        readings = SensorReading.query.filter(SensorReading.timestamp >= start,
                                              SensorReading.timestamp < end).all()
        avg = sum(r.fill_level for r in readings) / len(readings) if readings else 0
        result.append({"date": day.isoformat(), "avg_fill": round(avg, 1)})
    return jsonify(result)


@analytics_bp.get("/route-comparison")
@login_required
def route_comparison():
    """Return a simple naive vs urgent route distance comparison."""
    blocks = Block.query.count()
    urgent = Bin.query.filter(Bin.fill_level >= 70).count()
    return jsonify({"naive_stops": blocks, "urgent_stops": urgent,
                    "naive_distance": blocks * 900, "urgent_distance": max(300, urgent * 360)})
