



from datetime import date, timedelta

from auth import create_agent_token
from config import Config

KEY = {"X-API-Key": Config.MAKE_API_KEY}


# ---------- small helpers so each test reads like a sentence ----------

def future_weekday(days_ahead=7):
    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() > 4:          # skip Saturday and Sunday
        day += timedelta(days=1)
    return day.isoformat()


def next_sunday():
    day = date.today() + timedelta(days=7)
    while day.weekday() != 6:
        day += timedelta(days=1)
    return day.isoformat()


def get_slots(client, headers, doctor_id, day):
    response = client.get(f"/api/doctors/{doctor_id}/availability?date={day}", headers=headers)
    assert response.status_code == 200
    return response.get_json()["slots"]


def book(client, headers, doctor_id, day, time, reason="Routine check-up"):
    return client.post("/api/appointments", headers=headers, json={
        "doctor_id": doctor_id, "date": day, "time": time, "reason": reason})


def last_appointment_id(db):
    return db.execute("SELECT id FROM appointments ORDER BY id DESC LIMIT 1").fetchone()["id"]


# ---------- booking ----------

def test_booking_takes_the_slot(client, login, doctor):
    p1 = login("p1@test.local")
    day = future_weekday()
    slots = get_slots(client, p1, doctor, day)
    assert len(slots) > 1

    assert book(client, p1, doctor, day, slots[0]).status_code == 201
    assert slots[0] not in get_slots(client, p1, doctor, day)


def test_double_booking_is_blocked_and_offers_other_slots(client, login, doctor):
    p1, p2 = login("p1@test.local"), login("p2@test.local")
    day = future_weekday()
    slots = get_slots(client, p1, doctor, day)

    assert book(client, p1, doctor, day, slots[0]).status_code == 201
    second = book(client, p2, doctor, day, slots[0])
    assert second.status_code == 409
    assert slots[0] not in second.get_json()["available_slots"]


def test_cannot_book_in_the_past(client, login, doctor):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    response = book(client, login("p1@test.local"), doctor, yesterday, "09:00")
    assert response.status_code in (400, 409)


def test_cannot_book_when_the_doctor_does_not_work(client, login, doctor):
    response = book(client, login("p1@test.local"), doctor, next_sunday(), "09:00")
    assert 400 <= response.status_code < 500


def test_cannot_book_an_unknown_doctor(client, login):
    response = book(client, login("p1@test.local"), 9999, future_weekday(), "09:00")
    assert response.status_code in (400, 404)


def test_booking_needs_a_login(client, doctor):
    response = client.post("/api/appointments", json={
        "doctor_id": doctor, "date": future_weekday(), "time": "09:00", "reason": "x"})
    assert response.status_code == 401


# ---------- privacy between patients ----------

def test_patient_only_sees_their_own_appointments(client, login, doctor, db):
    p1, p2 = login("p1@test.local"), login("p2@test.local")
    day = future_weekday()
    book(client, p1, doctor, day, get_slots(client, p1, doctor, day)[0])

    assert len(client.get("/api/appointments", headers=p1).get_json()) == 1
    assert client.get("/api/appointments", headers=p2).get_json() == []


def test_other_patients_appointment_looks_like_it_does_not_exist(client, login, doctor, db):
    p1, p2 = login("p1@test.local"), login("p2@test.local")
    day = future_weekday()
    slots = get_slots(client, p1, doctor, day)
    book(client, p1, doctor, day, slots[0])
    appointment_id = last_appointment_id(db)

    assert client.get(f"/api/appointments/{appointment_id}", headers=p2).status_code == 404
    assert client.post(f"/api/appointments/{appointment_id}/cancel", headers=p2).status_code == 404
    reschedule = client.post(f"/api/appointments/{appointment_id}/reschedule", headers=p2,
                             json={"date": day, "time": slots[1]})
    assert reschedule.status_code == 404


def test_agent_cannot_cancel_another_patients_appointment(client, login, doctor, db):
    p1 = login("p1@test.local")
    day = future_weekday()
    book(client, p1, doctor, day, get_slots(client, p1, doctor, day)[0])
    appointment_id = last_appointment_id(db)

    p2_id = db.execute("SELECT id FROM users WHERE email = 'p2@test.local'").fetchone()["id"]
    headers = {"Authorization": "Bearer " + create_agent_token(p2_id), **KEY}
    response = client.post("/api/agent/cancel", headers=headers,
                           json={"appointment_id": appointment_id})
    assert response.status_code == 404
    status = db.execute("SELECT status FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
    assert status["status"] == "booked"


# ---------- cancel and reschedule ----------

def test_cancelling_frees_the_slot_for_someone_else(client, login, doctor, db):
    p1, p2 = login("p1@test.local"), login("p2@test.local")
    day = future_weekday()
    slot = get_slots(client, p1, doctor, day)[0]
    book(client, p1, doctor, day, slot)
    appointment_id = last_appointment_id(db)

    assert client.post(f"/api/appointments/{appointment_id}/cancel", headers=p1).status_code == 200
    assert slot in get_slots(client, p2, doctor, day)
    assert book(client, p2, doctor, day, slot).status_code == 201


def test_rescheduling_moves_the_booking_and_frees_the_old_slot(client, login, doctor, db):
    p1 = login("p1@test.local")
    day = future_weekday()
    slots = get_slots(client, p1, doctor, day)
    book(client, p1, doctor, day, slots[0])
    appointment_id = last_appointment_id(db)

    response = client.post(f"/api/appointments/{appointment_id}/reschedule", headers=p1,
                           json={"date": day, "time": slots[1]})
    assert response.status_code == 200
    free_now = get_slots(client, p1, doctor, day)
    assert slots[0] in free_now and slots[1] not in free_now


# ---------- reminders, end to end ----------

def test_reminder_is_due_once_and_hides_the_reason(client, login, doctor, db):
    p1 = login("p1@test.local")
    day = future_weekday()
    book(client, p1, doctor, day, get_slots(client, p1, doctor, day)[0], reason="private reason")
    appointment_id = last_appointment_id(db)

    due = client.get(f"/api/reminders/due?date={day}", headers=KEY).get_json()["reminders"]
    assert [item["appointment_id"] for item in due] == [appointment_id]
    assert due[0]["patient_email"] == "p1@test.local"
    assert "reason" not in due[0]

    sent = client.post("/api/reminders/sent", json={"appointment_id": appointment_id}, headers=KEY)
    assert sent.status_code == 200
    assert client.get(f"/api/reminders/due?date={day}", headers=KEY).get_json()["reminders"] == []
    again = client.post("/api/reminders/sent", json={"appointment_id": appointment_id}, headers=KEY)
    assert again.status_code == 404          # no duplicate reminders


def test_cancelled_appointments_get_no_reminder(client, login, doctor, db):
    p1 = login("p1@test.local")
    day = future_weekday()
    book(client, p1, doctor, day, get_slots(client, p1, doctor, day)[0])
    appointment_id = last_appointment_id(db)
    client.post(f"/api/appointments/{appointment_id}/cancel", headers=p1)

    assert client.get(f"/api/reminders/due?date={day}", headers=KEY).get_json()["reminders"] == []