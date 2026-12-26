import datetime

from flask import Blueprint, g, jsonify, request
from functools import wraps

from audit import log_action
from auth import api_key_is_valid
from db import get_db

bp = Blueprint("reminders", __name__, url_prefix="/api")


def api_key_required(view):
    """Only the automation (Make) may call these routes: no login, just the API key."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not api_key_is_valid():
            return jsonify(error="Missing or invalid API key"), 401
        g.via_agent = True  # so the audit log tags these actions as automated
        return view(*args, **kwargs)
    return wrapper


@bp.get("/reminders/due")
@api_key_required
def due_reminders():
    # Normally "tomorrow". The optional ?date=YYYY-MM-DD is for testing and demos.
    date_text = request.args.get("date", "").strip()
    if date_text:
        try:
            target = datetime.date.fromisoformat(date_text)
        except ValueError:
            return jsonify(error="date must look like 2027-01-08"), 400
    else:
        target = datetime.date.today() + datetime.timedelta(days=1)

    rows = get_db().execute(
        "SELECT a.id AS appointment_id, a.appointment_date, a.start_time, "
        "       u.full_name AS patient_name, u.email AS patient_email, "
        "       d.full_name AS doctor, dep.name AS department "
        "FROM appointments a "
        "JOIN users u ON u.id = a.patient_id "
        "JOIN doctors d ON d.id = a.doctor_id "
        "JOIN departments dep ON dep.id = d.department_id "
        "WHERE a.appointment_date = ? AND a.status = 'booked' "
        "  AND a.reminder_sent_at IS NULL "
        "ORDER BY a.start_time",
        (target.isoformat(),),
    ).fetchall()
    return jsonify(reminders=[dict(row) for row in rows])


@bp.post("/reminders/sent")
@api_key_required
def mark_reminder_sent():
    data = request.get_json(silent=True) or {}
    try:
        appointment_id = int(data.get("appointment_id"))
    except (TypeError, ValueError):
        return jsonify(error="appointment_id must be a number"), 400

    db = get_db()
    row = db.execute(
        "SELECT patient_id FROM appointments "
        "WHERE id = ? AND status = 'booked' AND reminder_sent_at IS NULL",
        (appointment_id,),
    ).fetchone()
    if row is None:
        return jsonify(error="Appointment not found or already reminded"), 404

    db.execute(
        "UPDATE appointments SET reminder_sent_at = datetime('now') WHERE id = ?",
        (appointment_id,),
    )
    db.commit()
    log_action(row["patient_id"], "reminder_sent", "appointment")
    return jsonify(message="Reminder recorded", appointment_id=appointment_id)