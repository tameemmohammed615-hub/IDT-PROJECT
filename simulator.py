"""REVA campus sensor simulator and simulated collection crew."""
import random
import threading
import time
from datetime import datetime, timedelta

from campus_config import CAMPUS_BLOCKS
from models import db, Bin, SensorReading, Alert, CollectionLog, User

_started = False
_faulty_until = {}


def _in_window(hour, start, end):
    """Return whether a decimal local hour falls in a half-open interval."""
    return start <= hour < end


def hourly_fill_rate(bin_obj, local_hour, weekday):
    """Return expected fill percentage per simulated hour for a campus bin."""
    block = bin_obj.block
    configured_block = next((item for item in CAMPUS_BLOCKS
                             if item["code"] == block.code), None)
    block_type = configured_block["type"] if configured_block else block.block_type
    waste = bin_obj.waste_type
    if block.code == "MESS":
        rate = {"WET": 15.0, "DRY": 8.0, "RECYCLABLE": 7.0}.get(waste, 3.0)
        if any(_in_window(local_hour, start, end)
               for start, end in ((7, 9), (12.5, 14), (19.5, 21.5))):
            rate *= 1.35
        return rate

    if block.code == "FC":
        rate = {"WET": 13.0, "DRY": 9.0, "RECYCLABLE": 8.0}.get(waste, 3.0)
        if any(_in_window(local_hour, start, end)
               for start, end in ((10, 11), (13, 15), (16, 19))):
            rate *= 1.4
        return rate

    if block_type == "hostel":
        rate = {"WET": 7.0, "DRY": 5.5, "RECYCLABLE": 4.5}.get(waste, 2.0)
        if any(_in_window(local_hour, start, end) for start, end in ((7, 9), (18, 22))):
            rate *= 1.6
        if weekday >= 5:
            rate *= 1.3
        return rate

    if block.code == "SPF":
        rate = {"WET": 2.5, "DRY": 3.5, "RECYCLABLE": 7.0}.get(waste, 2.0)
        if any(_in_window(local_hour, start, end) for start, end in ((5, 8), (17, 20))):
            rate *= 1.7
        return rate

    if block.code == "LIB":
        return {"WET": 2.5, "DRY": 3.2, "RECYCLABLE": 2.8}.get(waste, 1.0)

    if block.code == "ADM":
        rate = {"WET": 3.2, "DRY": 2.8, "RECYCLABLE": 2.4}.get(waste, 1.0)
    else:
        rate = {"WET": 6.0, "DRY": 5.0, "RECYCLABLE": 4.5}.get(waste, 1.5)
    if weekday == 6 or not _in_window(local_hour, 9, 16):
        return 0.05
    return rate


def start_simulator(app):
    """Start one daemon sensor simulator for this app process."""
    global _started
    if _started:
        return
    _started = True
    thread = threading.Thread(target=_simulate_loop, args=(app,), daemon=True)
    thread.start()


def _open_alert(bin_id, alert_type):
    """Return the existing open alert or create exactly one."""
    existing = Alert.query.filter_by(bin_id=bin_id, type=alert_type,
                                     resolved=False).first()
    if existing:
        return existing
    bin_obj = db.session.get(Bin, bin_id)
    alert = Alert(bin_id=bin_id, type=alert_type,
                  message=(f"{bin_obj.code} is full and requires collection"
                           if alert_type == "OVERFLOW" else
                           f"{bin_obj.code} sensor reported a fault"
                           if alert_type == "FAULTY" else
                           f"{bin_obj.code} battery is below 15%"))
    db.session.add(alert)
    return alert


def _auto_collect(bin_obj, now, speed):
    """Empty bins after the configured simulated-full dwell interval."""
    if bin_obj.fill_level < 85:
        bin_obj.full_since = None
        bin_obj.demo_full = False
        return False
    if bin_obj.full_since is None:
        bin_obj.full_since = now
        return False
    elapsed = (now - bin_obj.full_since).total_seconds()
    required_seconds = max(120 if bin_obj.demo_full else 0, 1200 / speed)
    if elapsed < required_seconds:
        return False
    staff = User.query.filter_by(role="STAFF").first()
    if not staff:
        return False
    fill_before = bin_obj.fill_level
    weight = round(fill_before / 100 * bin_obj.capacity_litres * 0.018, 2)
    bin_obj.fill_level = round(random.uniform(0, 5), 1)
    bin_obj.status = "OK"
    bin_obj.last_collected = now
    bin_obj.full_since = None
    bin_obj.demo_full = False
    Alert.query.filter_by(bin_id=bin_obj.id, type="OVERFLOW",
                          resolved=False).update({"resolved": True})
    db.session.add(CollectionLog(bin_id=bin_obj.id, staff_id=staff.id,
                                 collected_at=now, fill_before=fill_before,
                                 weight_kg_estimate=weight))
    return True


def _simulate_loop(app):
    """Update every sensor, raise deduplicated alerts and simulate collections."""
    while True:
        interval = 5
        now = datetime.utcnow()
        local_now = now + timedelta(hours=5, minutes=30)
        with app.app_context():
            speed = app.config.get("SIMULATION_SPEED", 1)
            low_battery_count = Alert.query.filter_by(type="LOW_BATTERY",
                                                       resolved=False).count()
            active_faults = Bin.query.filter_by(status="FAULTY").count()
            for bin_obj in Bin.query.all():
                if _auto_collect(bin_obj, now, speed):
                    bin_obj.last_updated = now
                    db.session.add(SensorReading(bin_id=bin_obj.id,
                                                 fill_level=bin_obj.fill_level,
                                                 timestamp=now))
                    continue

                if bin_obj.status == "FAULTY":
                    if time.monotonic() < _faulty_until.get(bin_obj.id, 0):
                        bin_obj.last_updated = now
                        continue
                    bin_obj.status = ("FULL" if bin_obj.fill_level >= 85 else
                                      "WARNING" if bin_obj.fill_level >= 60 else "OK")
                    Alert.query.filter_by(bin_id=bin_obj.id, type="FAULTY",
                                          resolved=False).update({"resolved": True})
                    active_faults = max(0, active_faults - 1)

                if active_faults < 2 and random.randrange(300) == 0:
                    bin_obj.status = "FAULTY"
                    _faulty_until[bin_obj.id] = (
                        time.monotonic() + random.uniform(60, 120) / speed)
                    _open_alert(bin_obj.id, "FAULTY")
                    active_faults += 1
                else:
                    rate = hourly_fill_rate(
                        bin_obj, local_now.hour + local_now.minute / 60,
                        local_now.weekday())
                    increase = max(0, random.gauss(rate, max(0.08, rate * 0.12)))
                    bin_obj.fill_level = min(100, max(
                        0, bin_obj.fill_level + increase * speed / 720))
                    bin_obj.status = ("FULL" if bin_obj.fill_level >= 85 else
                                      "WARNING" if bin_obj.fill_level >= 60 else "OK")
                    if bin_obj.status == "FULL":
                        if bin_obj.full_since is None:
                            bin_obj.full_since = now
                        _open_alert(bin_obj.id, "OVERFLOW")
                    else:
                        bin_obj.full_since = None

                low_alert = Alert.query.filter_by(bin_id=bin_obj.id,
                                                  type="LOW_BATTERY",
                                                  resolved=False).first()
                drain = 1 / 720 * speed
                if bin_obj.battery_pct - drain < 15 and not low_alert and low_battery_count >= 2:
                    bin_obj.battery_pct = max(15.1, bin_obj.battery_pct)
                else:
                    bin_obj.battery_pct = max(0, bin_obj.battery_pct - drain)
                if bin_obj.battery_pct < 15 and not low_alert:
                    if low_battery_count < 2:
                        _open_alert(bin_obj.id, "LOW_BATTERY")
                        low_battery_count += 1
                    else:
                        bin_obj.battery_pct = 15.1

                bin_obj.last_updated = now
                db.session.add(SensorReading(bin_id=bin_obj.id,
                                             fill_level=bin_obj.fill_level,
                                             timestamp=now))
            db.session.commit()
        time.sleep(interval)
