import sqlite3
from datetime import date, datetime, timedelta

from flask import Blueprint, g, jsonify, request

from audit import log_action
from auth import login_required
from db import get_db
from slots import free_slots

bp = Blueprint("appointments", __name__, url_prefix="/api")

MAX_DAYS_AHEAD = 60
VALID_STATUSES = ("booked", "cancelled", "completed")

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

def slot_unavailable(db, doctor_id, day, message):
    return jsonify(
        error=message,
        date=day.isoformat(),
        available_slots=free_slots(db, doctor_id, day),
    ), 409

def fetch_own_appointment(db, appointment_id, patient_id):
    return db.execute(
        APPOINTMENT_SELECT + "WHERE a.id = ? AND a.patient_id = ?",
        (appointment_id, patient_id),
    ).fetchone()


def appointment_has_started(appointment):
    start = datetime.strptime(
        f"{appointment['appointment_date']} {appointment['start_time']}",
        "%Y-%m-%d %H:%M",
    )
    return start <= datetime.now()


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
        return slot_unavailable(db, doctor_id, day, "That time slot is not available")
  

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
        return slot_unavailable(db, doctor_id, day, "That time slot was just taken")

    log_action(
        patient_id, "book_appointment", "appointment", cur.lastrowid,
        f"doctor {doctor_id} on {day.isoformat()} at {start_time}",
    )
    appointment = db.execute(
        APPOINTMENT_SELECT + "WHERE a.id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(dict(appointment)), 201
@bp.get("/appointments")
@login_required("patient")
def my_appointments():
    status = request.args.get("status")
    query = APPOINTMENT_SELECT + "WHERE a.patient_id = ?"
    params = [g.current_user["id"]]

    if status:
        if status not in VALID_STATUSES:
            return jsonify(
                error="status must be one of: " + ", ".join(VALID_STATUSES)
            ), 400
        query += " AND a.status = ?"
        params.append(status)

    query += " ORDER BY a.appointment_date DESC, a.start_time DESC"
    rows = get_db().execute(query, params).fetchall()
    return jsonify([dict(row) for row in rows])

@bp.get("/appointments/<int:appointment_id>")
@login_required("patient")
def get_appointment(appointment_id):
    row = fetch_own_appointment(get_db(), appointment_id, g.current_user["id"])
    if row is None:
        return jsonify(error="Appointment not found"), 404
    return jsonify(dict(row))
@bp.post("/appointments/<int:appointment_id>/cancel")
@login_required("patient")
def cancel_appointment(appointment_id):
    db = get_db()
    patient_id = g.current_user["id"]

    appointment = fetch_own_appointment(db, appointment_id, patient_id)
    if appointment is None:
        return jsonify(error="Appointment not found"), 404
    if appointment["status"] != "booked":
        return jsonify(
            error=f"Only booked appointments can be cancelled "
                  f"(this one is {appointment['status']})"
        ), 409
    if appointment_has_started(appointment):
        return jsonify(error="Past appointments cannot be cancelled"), 409

    db.execute(
        "UPDATE appointments SET status = 'cancelled', "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? AND patient_id = ?",
        (appointment_id, patient_id),
    )
    db.commit()
    log_action(patient_id, "cancel_appointment", "appointment", appointment_id)

    updated = fetch_own_appointment(db, appointment_id, patient_id)
    return jsonify(dict(updated))
@bp.post("/appointments/<int:appointment_id>/reschedule")
@login_required("patient")
def reschedule_appointment(appointment_id):
    data = request.get_json(silent=True) or {}
    day = parse_date(data.get("date"))
    new_time = str(data.get("time", "")).strip()

    if day is None:
        return jsonify(error="date is required, in YYYY-MM-DD format"), 400
    if not date_in_range(day):
        return jsonify(
            error=f"date must be between today and {MAX_DAYS_AHEAD} days ahead"
        ), 400
    if not new_time:
        return jsonify(error="time is required, like 09:30"), 400

    db = get_db()
    patient_id = g.current_user["id"]

    appointment = fetch_own_appointment(db, appointment_id, patient_id)
    if appointment is None:
        return jsonify(error="Appointment not found"), 404
    if appointment["status"] != "booked":
        return jsonify(
            error=f"Only booked appointments can be rescheduled "
                  f"(this one is {appointment['status']})"
        ), 409
    if appointment_has_started(appointment):
        return jsonify(error="Past appointments cannot be rescheduled"), 409

    if (day.isoformat() == appointment["appointment_date"]
            and new_time == appointment["start_time"]):
        return jsonify(error="That is already your appointment time"), 400

    if new_time not in free_slots(db, appointment["doctor_id"], day):
        return slot_unavailable(
            db, appointment["doctor_id"], day, "That time slot is not available"
        )

    clash = db.execute(
        "SELECT 1 FROM appointments WHERE patient_id = ? AND appointment_date = ? "
        "AND start_time = ? AND status = 'booked' AND id != ?",
        (patient_id, day.isoformat(), new_time, appointment_id),
    ).fetchone()
    if clash:
        return jsonify(error="You already have an appointment at that time"), 409

    try:
        db.execute(
            "UPDATE appointments SET appointment_date = ?, start_time = ?, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND patient_id = ? AND status = 'booked'",
            (day.isoformat(), new_time, appointment_id, patient_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return slot_unavailable(
            db, appointment["doctor_id"], day, "That time slot was just taken"
        )

    log_action(
        patient_id, "reschedule_appointment", "appointment", appointment_id,
        f"from {appointment['appointment_date']} {appointment['start_time']} "
        f"to {day.isoformat()} {new_time}",
    )
    updated = fetch_own_appointment(db, appointment_id, patient_id)
    return jsonify(dict(updated))

@bp.get("/doctors/<int:doctor_id>/next-available")
def next_available(doctor_id):
    days = min(max(request.args.get("days", 14, type=int), 1), MAX_DAYS_AHEAD)
    limit = min(max(request.args.get("limit", 5, type=int), 1), 10)

    db = get_db()
    doctor = find_active_doctor(db, doctor_id)
    if doctor is None:
        return jsonify(error="Doctor not found"), 404

    found = []
    today = date.today()
    for offset in range(days + 1):
        day = today + timedelta(days=offset)
        for slot in free_slots(db, doctor_id, day):
            found.append({"date": day.isoformat(), "time": slot})
            if len(found) >= limit:
                break
        if len(found) >= limit:
            break

    return jsonify(doctor_id=doctor["id"], doctor=doctor["full_name"], slots=found)