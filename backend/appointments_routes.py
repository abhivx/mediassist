import sqlite3
from datetime import date, datetime, timedelta

from flask import Blueprint, g, jsonify, request

from audit import log_action
from auth import login_required
from db import get_db
from slots import free_slots

bp = Blueprint("appointments", __name__, url_prefix="/api")

MAX_DAYS_AHEAD = 60

APPOINTMENT_SELECT = (
    "SELECT a.id, a.appointment_date, a.start_time, a.status, a.reason, "
    "d.id AS doctor_id, d.full_name AS doctor, dep.name AS department "
    "FROM appointments a "
    "JOIN doctors d ON d.id = a.doctor_id "
    "JOIN departments dep ON dep.id = d.department_id "
)


def parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def date_in_range(day):
    today = date.today()
    return today <= day <= today + timedelta(days=MAX_DAYS_AHEAD)


def find_active_doctor(db, doctor_id):
    return db.execute(
        "SELECT id, full_name FROM doctors WHERE id = ? AND is_active = 1",
        (doctor_id,),
    ).fetchone()


@bp.get("/doctors/<int:doctor_id>/availability")
def doctor_availability(doctor_id):
    day = parse_date(request.args.get("date"))
    if day is None:
        return jsonify(error="date is required, in YYYY-MM-DD format"), 400
    if not date_in_range(day):
        return jsonify(
            error=f"date must be between today and {MAX_DAYS_AHEAD} days ahead"
        ), 400

    db = get_db()
    doctor = find_active_doctor(db, doctor_id)
    if doctor is None:
        return jsonify(error="Doctor not found"), 404

    return jsonify(
        doctor_id=doctor["id"],
        doctor=doctor["full_name"],
        date=day.isoformat(),
        slots=free_slots(db, doctor_id, day),
    )


@bp.post("/appointments")
@login_required("patient")
def book_appointment():
    data = request.get_json(silent=True) or {}
    doctor_id = data.get("doctor_id")
    day = parse_date(data.get("date"))
    start_time = str(data.get("time", "")).strip()
    reason = str(data.get("reason", "")).strip()[:200]

    if not isinstance(doctor_id, int) or isinstance(doctor_id, bool):
        return jsonify(error="doctor_id must be a number"), 400
    if day is None:
        return jsonify(error="date is required, in YYYY-MM-DD format"), 400
    if not date_in_range(day):
        return jsonify(
            error=f"date must be between today and {MAX_DAYS_AHEAD} days ahead"
        ), 400
    if not start_time:
        return jsonify(error="time is required, like 09:30"), 400

    db = get_db()
    if find_active_doctor(db, doctor_id) is None:
        return jsonify(error="Doctor not found"), 404
    if start_time not in free_slots(db, doctor_id, day):
        return jsonify(error="That time slot is not available"), 409

    patient_id = g.current_user["id"]
    clash = db.execute(
        "SELECT 1 FROM appointments WHERE patient_id = ? "
        "AND appointment_date = ? AND start_time = ? AND status = 'booked'",
        (patient_id, day.isoformat(), start_time),
    ).fetchone()
    if clash:
        return jsonify(error="You already have an appointment at that time"), 409

    try:
        cur = db.execute(
            "INSERT INTO appointments "
            "(patient_id, doctor_id, appointment_date, start_time, reason) "
            "VALUES (?, ?, ?, ?, ?)",
            (patient_id, doctor_id, day.isoformat(), start_time, reason),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="That time slot was just taken"), 409

    log_action(
        patient_id, "book_appointment", "appointment", cur.lastrowid,
        f"doctor {doctor_id} on {day.isoformat()} at {start_time}",
    )
    appointment = db.execute(
        APPOINTMENT_SELECT + "WHERE a.id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(dict(appointment)), 201