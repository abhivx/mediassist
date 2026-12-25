import re
from datetime import date, datetime

from flask import Blueprint, g, jsonify, request

from audit import log_action
from auth import login_required
from db import get_db
from slots import expand_window
from appointments_routes import VALID_STATUSES, parse_date

bp = Blueprint("admin", __name__, url_prefix="/api/admin")

@bp.get("/users")
@login_required("admin")
def list_users():
    rows = get_db().execute(
        "SELECT id, full_name, email, phone, role, created_at FROM users ORDER BY id"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


DOCTOR_SELECT = (
    "SELECT d.id, d.full_name, d.qualification, d.is_active, "
    "dep.id AS department_id, dep.name AS department "
    "FROM doctors d JOIN departments dep ON dep.id = d.department_id "
)


def department_exists(db, department_id):
    if not isinstance(department_id, int) or isinstance(department_id, bool):
        return False
    return db.execute(
        "SELECT 1 FROM departments WHERE id = ?", (department_id,)
    ).fetchone() is not None


@bp.get("/doctors")
@login_required("admin")
def admin_list_doctors():
    rows = get_db().execute(
        DOCTOR_SELECT + "ORDER BY dep.name, d.full_name"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@bp.post("/doctors")
@login_required("admin")
def create_doctor():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    qualification = str(data.get("qualification", "")).strip()[:100]
    department_id = data.get("department_id")

    if len(full_name) < 3:
        return jsonify(error="full_name must be at least 3 characters"), 400
    db = get_db()
    if not department_exists(db, department_id):
        return jsonify(error="department_id is missing or unknown"), 400

    cur = db.execute(
        "INSERT INTO doctors (full_name, department_id, qualification) "
        "VALUES (?, ?, ?)",
        (full_name, department_id, qualification),
    )
    db.commit()
    log_action(g.current_user["id"], "create_doctor", "doctor", cur.lastrowid, full_name)

    doctor = db.execute(DOCTOR_SELECT + "WHERE d.id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(doctor)), 201


@bp.patch("/doctors/<int:doctor_id>")
@login_required("admin")
def update_doctor(doctor_id):
    data = request.get_json(silent=True) or {}
    db = get_db()

    if db.execute("SELECT 1 FROM doctors WHERE id = ?", (doctor_id,)).fetchone() is None:
        return jsonify(error="Doctor not found"), 404

    updates = {}
    if "full_name" in data:
        name = str(data["full_name"]).strip()
        if len(name) < 3:
            return jsonify(error="full_name must be at least 3 characters"), 400
        updates["full_name"] = name
    if "qualification" in data:
        updates["qualification"] = str(data["qualification"]).strip()[:100]
    if "department_id" in data:
        if not department_exists(db, data["department_id"]):
            return jsonify(error="department_id is unknown"), 400
        updates["department_id"] = data["department_id"]
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify(error="is_active must be true or false"), 400
        updates["is_active"] = 1 if data["is_active"] else 0

    if not updates:
        return jsonify(error="Nothing to update"), 400

    if updates.get("is_active") == 0:
        upcoming = db.execute(
            "SELECT COUNT(*) FROM appointments WHERE doctor_id = ? "
            "AND status = 'booked' AND appointment_date >= ?",
            (doctor_id, date.today().isoformat()),
        ).fetchone()[0]
        if upcoming:
            return jsonify(
                error=f"Doctor has {upcoming} upcoming booked appointment(s). "
                      "Cancel or move them first."
            ), 409

    set_clause = ", ".join(f"{column} = ?" for column in updates)
    db.execute(
        f"UPDATE doctors SET {set_clause} WHERE id = ?",
        (*updates.values(), doctor_id),
    )
    db.commit()
    log_action(
        g.current_user["id"], "update_doctor", "doctor", doctor_id,
        ", ".join(updates),
    )

    doctor = db.execute(DOCTOR_SELECT + "WHERE d.id = ?", (doctor_id,)).fetchone()
    return jsonify(dict(doctor))
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
ALLOWED_SLOT_MINUTES = (10, 15, 20, 30, 45, 60)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate_schedule(entries):
    if not isinstance(entries, list) or len(entries) > 14:
        return None, "schedule must be a list of at most 14 time windows"

    clean = []
    for entry in entries:
        if not isinstance(entry, dict):
            return None, "each schedule entry must be an object"
        day = entry.get("day_of_week")
        start = entry.get("start_time")
        end = entry.get("end_time")
        minutes = entry.get("slot_minutes", 30)

        if not is_int(day) or not 0 <= day <= 6:
            return None, "day_of_week must be 0 (Monday) to 6 (Sunday)"
        if not (isinstance(start, str) and TIME_PATTERN.match(start)
                and isinstance(end, str) and TIME_PATTERN.match(end)):
            return None, "start_time and end_time must look like 09:00"
        if not is_int(minutes) or minutes not in ALLOWED_SLOT_MINUTES:
            return None, "slot_minutes must be one of " + ", ".join(
                str(m) for m in ALLOWED_SLOT_MINUTES
            )
        if not expand_window(start, end, minutes):
            return None, "each time window must be long enough for at least one slot"
        clean.append((day, start, end, minutes))

    clean.sort()
    for previous, current in zip(clean, clean[1:]):
        if previous[0] == current[0] and previous[2] > current[1]:
            return None, "time windows on the same day overlap"
    return clean, None


def schedule_rows(db, doctor_id):
    rows = db.execute(
        "SELECT id, day_of_week, start_time, end_time, slot_minutes "
        "FROM doctor_schedules WHERE doctor_id = ? "
        "ORDER BY day_of_week, start_time",
        (doctor_id,),
    ).fetchall()
    return [dict(row) for row in rows]


@bp.get("/doctors/<int:doctor_id>/schedule")
@login_required("admin")
def get_doctor_schedule(doctor_id):
    db = get_db()
    if db.execute("SELECT 1 FROM doctors WHERE id = ?", (doctor_id,)).fetchone() is None:
        return jsonify(error="Doctor not found"), 404
    return jsonify(schedule_rows(db, doctor_id))


@bp.put("/doctors/<int:doctor_id>/schedule")
@login_required("admin")
def replace_doctor_schedule(doctor_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    if db.execute("SELECT 1 FROM doctors WHERE id = ?", (doctor_id,)).fetchone() is None:
        return jsonify(error="Doctor not found"), 404

    clean, error = validate_schedule(data.get("schedule"))
    if error:
        return jsonify(error=error), 400

    valid_slots = set()
    for day, start, end, minutes in clean:
        for slot in expand_window(start, end, minutes):
            valid_slots.add((day, slot))

    upcoming = db.execute(
        "SELECT id, appointment_date, start_time FROM appointments "
        "WHERE doctor_id = ? AND status = 'booked' AND appointment_date >= ?",
        (doctor_id, date.today().isoformat()),
    ).fetchall()
    conflicts = []
    for appointment in upcoming:
        weekday = datetime.strptime(appointment["appointment_date"], "%Y-%m-%d").weekday()
        if (weekday, appointment["start_time"]) not in valid_slots:
            conflicts.append({
                "appointment_id": appointment["id"],
                "date": appointment["appointment_date"],
                "time": appointment["start_time"],
            })
    if conflicts:
        return jsonify(
            error="This schedule would leave booked appointments without a valid slot",
            conflicting_appointments=conflicts,
        ), 409

    db.execute("DELETE FROM doctor_schedules WHERE doctor_id = ?", (doctor_id,))
    db.executemany(
        "INSERT INTO doctor_schedules "
        "(doctor_id, day_of_week, start_time, end_time, slot_minutes) "
        "VALUES (?, ?, ?, ?, ?)",
        [(doctor_id, day, start, end, minutes) for day, start, end, minutes in clean],
    )
    db.commit()
    log_action(
        g.current_user["id"], "replace_schedule", "doctor", doctor_id,
        f"{len(clean)} time window(s)",
    )
    return jsonify(schedule_rows(db, doctor_id))
ADMIN_APPOINTMENT_SELECT = (
    "SELECT a.id, a.appointment_date, a.start_time, a.status, a.reason, "
    "a.created_at, a.updated_at, "
    "u.id AS patient_id, u.full_name AS patient, "
    "d.id AS doctor_id, d.full_name AS doctor, dep.name AS department "
    "FROM appointments a "
    "JOIN users u ON u.id = a.patient_id "
    "JOIN doctors d ON d.id = a.doctor_id "
    "JOIN departments dep ON dep.id = d.department_id "
)


@bp.get("/appointments")
@login_required("admin")
def admin_list_appointments():
    conditions = []
    params = []

    status = request.args.get("status")
    if status:
        if status not in VALID_STATUSES:
            return jsonify(
                error="status must be one of: " + ", ".join(VALID_STATUSES)
            ), 400
        conditions.append("a.status = ?")
        params.append(status)

    for name, column in (("doctor_id", "a.doctor_id"), ("patient_id", "a.patient_id")):
        if name in request.args:
            value = request.args.get(name, type=int)
            if value is None:
                return jsonify(error=f"{name} must be a number"), 400
            conditions.append(f"{column} = ?")
            params.append(value)

    for name, operator in (("date_from", ">="), ("date_to", "<=")):
        if name in request.args:
            day = parse_date(request.args.get(name))
            if day is None:
                return jsonify(error=f"{name} must be in YYYY-MM-DD format"), 400
            conditions.append(f"a.appointment_date {operator} ?")
            params.append(day.isoformat())

    limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
    offset = max(request.args.get("offset", 0, type=int), 0)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    db = get_db()
    total = db.execute(
        "SELECT COUNT(*) FROM appointments a" + where, params
    ).fetchone()[0]
    rows = db.execute(
        ADMIN_APPOINTMENT_SELECT + where
        + " ORDER BY a.appointment_date DESC, a.start_time DESC LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()

    return jsonify(
        total=total, limit=limit, offset=offset,
        appointments=[dict(row) for row in rows],
    )


@bp.get("/summary")
@login_required("admin")
def admin_summary():
    db = get_db()
    by_status = {status: 0 for status in VALID_STATUSES}
    for row in db.execute(
        "SELECT status, COUNT(*) AS n FROM appointments GROUP BY status"
    ):
        by_status[row["status"]] = row["n"]

    upcoming = db.execute(
        "SELECT COUNT(*) FROM appointments WHERE status = 'booked' "
        "AND appointment_date >= ?",
        (date.today().isoformat(),),
    ).fetchone()[0]

    by_department = {
        row["name"]: row["n"]
        for row in db.execute(
            "SELECT dep.name AS name, COUNT(*) AS n FROM appointments a "
            "JOIN doctors d ON d.id = a.doctor_id "
            "JOIN departments dep ON dep.id = d.department_id "
            "WHERE a.status = 'booked' GROUP BY dep.name ORDER BY dep.name"
        )
    }

    return jsonify(
        appointments_by_status=by_status,
        upcoming_booked=upcoming,
        booked_by_department=by_department,
        patients=db.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'patient'"
        ).fetchone()[0],
        active_doctors=db.execute(
            "SELECT COUNT(*) FROM doctors WHERE is_active = 1"
        ).fetchone()[0],
    )
def set_appointment_status(appointment_id, new_status, action):
    db = get_db()
    appointment = db.execute(
        ADMIN_APPOINTMENT_SELECT + "WHERE a.id = ?", (appointment_id,)
    ).fetchone()
    if appointment is None:
        return jsonify(error="Appointment not found"), 404
    if appointment["status"] != "booked":
        return jsonify(
            error=f"Only booked appointments can be changed "
                  f"(this one is {appointment['status']})"
        ), 409

    if new_status == "completed":
        start = datetime.strptime(
            f"{appointment['appointment_date']} {appointment['start_time']}",
            "%Y-%m-%d %H:%M",
        )
        if start > datetime.now():
            return jsonify(
                error="An appointment in the future cannot be marked completed"
            ), 409

    db.execute(
        "UPDATE appointments SET status = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND status = 'booked'",
        (new_status, appointment_id),
    )
    db.commit()

    data = request.get_json(silent=True) or {}
    note = str(data.get("note", "")).strip()[:200]
    log_action(
        g.current_user["id"], action, "appointment", appointment_id, note or None
    )

    updated = db.execute(
        ADMIN_APPOINTMENT_SELECT + "WHERE a.id = ?", (appointment_id,)
    ).fetchone()
    return jsonify(dict(updated))


@bp.post("/appointments/<int:appointment_id>/cancel")
@login_required("admin")
def admin_cancel_appointment(appointment_id):
    return set_appointment_status(appointment_id, "cancelled", "admin_cancel_appointment")


@bp.post("/appointments/<int:appointment_id>/complete")
@login_required("admin")
def admin_complete_appointment(appointment_id):
    return set_appointment_status(appointment_id, "completed", "admin_complete_appointment")

@bp.get("/audit-log")
@login_required("admin")
def view_audit_log():
    limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
    source = request.args.get("source")
    query = ("SELECT a.id, a.created_at, a.action, a.entity, a.entity_id, "
             "a.details, a.source, u.full_name AS user "
             "FROM audit_log a LEFT JOIN users u ON u.id = a.user_id")
    params = []
    if source:
        if source not in ("web", "agent"):
            return jsonify(error="source must be web or agent"), 400
        query += " WHERE a.source = ?"
        params.append(source)
    query += " ORDER BY a.id DESC LIMIT ?"
    params.append(limit)
    rows = get_db().execute(query, params).fetchall()
    return jsonify([dict(row) for row in rows])
