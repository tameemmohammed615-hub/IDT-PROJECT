"""Public complaints, leaderboard and CSV exports."""
import csv
import io
from flask import Blueprint, jsonify, request, Response
from flask_login import login_required, current_user
from models import db, Complaint, Block, Bin, Alert

reports_bp = Blueprint("reports", __name__, url_prefix="/api")


@reports_bp.post("/complaints")
def create_complaint():
    """Submit a public complaint."""
    data = request.get_json(silent=True) or {}
    block_id = data.get("block_id")
    category = str(data.get("category", "")).upper()
    description = str(data.get("description", "")).strip()
    if not block_id or category not in ("OVERFLOW", "WRONG_SEGREGATION", "DAMAGED_BIN"):
        return jsonify({"error": "Valid block_id and category are required"}), 400
    if not description or len(description) > 500:
        return jsonify({"error": "Description must be 1-500 characters"}), 400
    if not db.session.get(Block, int(block_id)):
        return jsonify({"error": "Block not found"}), 404
    bin_id = data.get("bin_id")
    complaint = Complaint(block_id=int(block_id),
                          bin_id=int(bin_id) if bin_id else None,
                          category=category, description=description,
                          status="OPEN")
    db.session.add(complaint)
    db.session.commit()
    return jsonify({"success": True, "id": complaint.id}), 201


@reports_bp.get("/complaints")
@login_required
def complaints():
    """List complaints for staff and admins."""
    query = Complaint.query
    status = request.args.get("status")
    if status:
        query = query.filter_by(status=status.upper())
    items = query.order_by(Complaint.created_at.desc()).all()
    return jsonify([{"id": c.id, "block_id": c.block_id,
                     "block_name": c.block.name if c.block else None,
                     "bin_id": c.bin_id, "category": c.category,
                     "description": c.description, "status": c.status,
                     "created_at": c.created_at.isoformat()} for c in items])


@reports_bp.put("/complaints/<int:complaint_id>")
@login_required
def update_complaint(complaint_id):
    """Update complaint status (admin/staff)."""
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        return jsonify({"error": "Complaint not found"}), 404
    status = str((request.get_json(silent=True) or {}).get("status", "")).upper()
    if status not in ("OPEN", "IN_PROGRESS", "RESOLVED"):
        return jsonify({"error": "Invalid status"}), 400
    complaint.status = status
    db.session.commit()
    return jsonify({"success": True})


@reports_bp.get("/green-score")
def green_score():
    """Rank blocks using fills, open alerts and complaints."""
    result = []
    for block in Block.query.filter(Block.block_type != "depot").all():
        overflow_incidents = Alert.query.join(Bin).filter(Bin.block_id == block.id,
                                                          Alert.type == "OVERFLOW").count()
        complaints = Complaint.query.filter_by(block_id=block.id).count()
        wrong = Complaint.query.filter_by(block_id=block.id,
                                          category="WRONG_SEGREGATION").count()
        average_fill = (sum(b.fill_level for b in block.bins) / len(block.bins)
                        if block.bins else 0)
        score = max(0, 100 - overflow_incidents * 8 - complaints * 5 -
                    wrong * 7 - max(0, average_fill - 45) * 0.35)
        result.append({"block_id": block.id, "block_name": block.name,
                       "score": round(score, 1)})
    result.sort(key=lambda item: item["score"], reverse=True)
    for rank, item in enumerate(result, 1):
        item["rank"] = rank
        item["badge"] = "Gold" if rank == 1 else ("Silver" if rank == 2 else
                                                  "Bronze" if rank == 3 else "")
    return jsonify(result)


@reports_bp.get("/report/export")
@login_required
def export_report():
    """Export bin state CSV, restricted to admin users."""
    if current_user.role != "ADMIN":
        return jsonify({"error": "Administrator access required"}), 403
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["code", "block", "waste_type", "fill_level", "status",
                     "battery_pct", "last_updated"])
    for bin_obj in Bin.query.all():
        writer.writerow([bin_obj.code, bin_obj.block.name if bin_obj.block else "",
                         bin_obj.waste_type, round(bin_obj.fill_level, 1),
                         bin_obj.status, round(bin_obj.battery_pct, 1),
                         bin_obj.last_updated.isoformat() if bin_obj.last_updated else ""])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=ecocampus_report.csv"})
