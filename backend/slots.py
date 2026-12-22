from datetime import datetime


def _to_minutes(hhmm):
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def _to_hhmm(total_minutes):
    return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def all_slots(db, doctor_id, day):
    rows = db.execute(
        "SELECT start_time, end_time, slot_minutes FROM doctor_schedules "
        "WHERE doctor_id = ? AND day_of_week = ? ORDER BY start_time",
        (doctor_id, day.weekday()),
    ).fetchall()

    slots = []
    for row in rows:
        current = _to_minutes(row["start_time"])
        end = _to_minutes(row["end_time"])
        step = row["slot_minutes"]
        while current + step <= end:
            slots.append(_to_hhmm(current))
            current += step
    return slots


def free_slots(db, doctor_id, day, now=None):
    booked = {
        row["start_time"]
        for row in db.execute(
            "SELECT start_time FROM appointments "
            "WHERE doctor_id = ? AND appointment_date = ? AND status = 'booked'",
            (doctor_id, day.isoformat()),
        )
    }
    now = now or datetime.now()

    result = []
    for slot in all_slots(db, doctor_id, day):
        if slot in booked:
            continue
        slot_time = datetime.combine(day, datetime.strptime(slot, "%H:%M").time())
        if slot_time <= now:
            continue
        result.append(slot)
    return result