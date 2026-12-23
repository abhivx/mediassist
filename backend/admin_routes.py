from datetime import date

from flask import Blueprint, g, jsonify, request

from audit import log_action
from auth import login_required
from db import get_db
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