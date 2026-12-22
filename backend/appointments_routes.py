from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from slots import free_slots

bp = Blueprint("appointments", __name__, url_prefix="/api")

MAX_DAYS_AHEAD = 60


def parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


@bp.get("/doctors/<int:doctor_id>/availability")
def doctor_availability(doctor_id):
    day = parse_date(request.args.get("date"))
    if day is None:
        return jsonify(error="date is required, in YYYY-MM-DD format"), 400

    today = date.today()
    if day < today or day > today + timedelta(days=MAX_DAYS_AHEAD):
        return jsonify(
            error=f"date must be between today and {MAX_DAYS_AHEAD} days ahead"
        ), 400

    db = get_db()
    doctor = db.execute(
        "SELECT id, full_name FROM doctors WHERE id = ? AND is_active = 1",
        (doctor_id,),
    ).fetchone()
    if doctor is None:
        return jsonify(error="Doctor not found"), 404

    return jsonify(
        doctor_id=doctor["id"],
        doctor=doctor["full_name"],
        date=day.isoformat(),
        slots=free_slots(db, doctor_id, day),
    )