"""Fill-level prediction using manual linear regression."""
from datetime import datetime


def predict_fill(readings):
    """Estimate fill rate (% per hour) and hours until overflow.

    Time complexity: O(n) for n SensorReading rows; O(1) extra space.
    """
    if not readings:
        return {"fill_rate": 0, "hours_to_full": None}
    ordered = sorted(readings, key=lambda r: r.timestamp)
    origin = ordered[0].timestamp
    if isinstance(origin, str):
        origin = datetime.fromisoformat(origin)
    xs = [(r.timestamp - origin).total_seconds() / 3600 for r in ordered]
    ys = [float(r.fill_level) for r in ordered]
    n = len(xs)
    sum_x = sum(xs)
    sum_y = sum(ys)
    sum_xy = sum(x * y for x, y in zip(xs, ys))
    sum_xx = sum(x * x for x in xs)
    denominator = n * sum_xx - sum_x * sum_x
    slope = (n * sum_xy - sum_x * sum_y) / denominator if denominator else 0
    latest = ys[-1]
    hours = max(0, (100 - latest) / slope) if slope > 0.2 else None
    return {"fill_rate": round(slope, 3), "hours_to_full": round(hours, 2) if hours is not None else None}
