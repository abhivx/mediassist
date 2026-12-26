from flask import Blueprint, jsonify, request

from appointments_routes import (
    cancel_appointment,
    doctor_availability,
    next_available,
    reschedule_appointment,
)

bp = Blueprint("agent_tools", __name__, url_prefix="/api/agent")


def _to_int(value):
    """Turn 7 or "7" into 7. Anything else (including True) becomes None."""
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@bp.get("/availability")
def agent_availability():
    doctor_id = request.args.get("doctor_id", type=int)
    if doctor_id is None:
        return jsonify(error="doctor_id is required"), 400
    return doctor_availability(doctor_id)


@bp.get("/next-available")
def agent_next_available():
    doctor_id = request.args.get("doctor_id", type=int)
    if doctor_id is None:
        return jsonify(error="doctor_id is required"), 400
    return next_available(doctor_id)


@bp.post("/cancel")
def agent_cancel():
    data = request.get_json(silent=True) or {}
    appointment_id = _to_int(data.get("appointment_id"))
    if appointment_id is None:
        return jsonify(error="appointment_id is required"), 400
    return cancel_appointment(appointment_id)


@bp.post("/reschedule")
def agent_reschedule():
    data = request.get_json(silent=True) or {}
    appointment_id = _to_int(data.get("appointment_id"))
    if appointment_id is None:
        return jsonify(error="appointment_id is required"), 400
    return reschedule_appointment(appointment_id)