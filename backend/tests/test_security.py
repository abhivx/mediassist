from auth import create_agent_token
from config import Config


def agent_headers(db, email, with_key=True):
    """What the Make agent sends: a short-lived agent token (+ the API key)."""
    user_id = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    headers = {"Authorization": "Bearer " + create_agent_token(user_id)}
    if with_key:
        headers["X-API-Key"] = Config.MAKE_API_KEY
    return headers


# ---------- Login and registration ----------

def test_health_is_public(client):
    assert client.get("/health").status_code == 200


def test_login_with_wrong_password_is_rejected(client):
    response = client.post("/api/auth/login", json={"email": "p1@test.local", "password": "wrong"})
    assert response.status_code == 401


def test_login_with_unknown_email_is_rejected(client):
    response = client.post("/api/auth/login", json={"email": "nobody@test.local", "password": "x"})
    assert response.status_code == 401


def test_me_needs_a_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_returns_the_logged_in_user(client, login):
    response = client.get("/api/auth/me", headers=login("p1@test.local"))
    assert response.status_code == 200
    assert response.get_json()["email"] == "p1@test.local"


def test_register_rejects_short_password(client):
    response = client.post("/api/auth/register", json={
        "full_name": "New Person", "email": "new@test.local", "password": "short"})
    assert response.status_code == 400


def test_register_rejects_duplicate_email(client):
    response = client.post("/api/auth/register", json={
        "full_name": "Copy Cat", "email": "p1@test.local", "password": "LongEnough123"})
    assert response.status_code == 409


def test_register_always_creates_a_patient(client, db):
    client.post("/api/auth/register", json={
        "full_name": "Sneaky", "email": "sneaky@test.local",
        "password": "LongEnough123", "role": "admin"})
    row = db.execute("SELECT role FROM users WHERE email = 'sneaky@test.local'").fetchone()
    assert row["role"] == "patient"


# ---------- Roles: who may do what ----------

def test_admin_routes_need_a_login(client):
    assert client.get("/api/admin/users").status_code == 401


def test_patient_cannot_use_admin_routes(client, login):
    headers = login("p1@test.local")
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/audit-log", headers=headers).status_code == 403


def test_admin_can_use_admin_routes(client, login):
    headers = login("admin@test.local")
    assert client.get("/api/admin/users", headers=headers).status_code == 200
    assert client.get("/api/admin/audit-log", headers=headers).status_code == 200


# ---------- Chat: only patients, never the agent ----------

def test_chat_needs_a_login(client):
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401


def test_admin_cannot_use_chat(client, login):
    response = client.post("/api/chat", json={"message": "hello"}, headers=login("admin@test.local"))
    assert response.status_code == 403


def test_agent_token_cannot_call_chat(client, db):
    response = client.post("/api/chat", json={"message": "hello"},
                           headers=agent_headers(db, "p1@test.local"))
    assert response.status_code == 403


def test_agent_token_cannot_read_chat_history(client, db):
    response = client.get("/api/chat/history", headers=agent_headers(db, "p1@test.local"))
    assert response.status_code == 403


def test_chat_history_is_private_per_patient(client, db, login):
    user_id = db.execute("SELECT id FROM users WHERE email = 'p1@test.local'").fetchone()["id"]
    db.execute(
        "INSERT INTO chat_messages (user_id, session_id, role, message) "
        "VALUES (?, 'test-session', 'patient', 'my private question')", (user_id,))
    db.commit()

    mine = client.get("/api/chat/history", headers=login("p1@test.local")).get_json()
    theirs = client.get("/api/chat/history", headers=login("p2@test.local")).get_json()
    assert [m["message"] for m in mine] == ["my private question"]
    assert theirs == []


# ---------- The agent's two locks: token AND API key ----------

def test_agent_token_without_api_key_is_rejected(client, db):
    response = client.get("/api/appointments",
                          headers=agent_headers(db, "p1@test.local", with_key=False))
    assert response.status_code == 401


def test_agent_token_with_api_key_is_accepted(client, db):
    response = client.get("/api/appointments", headers=agent_headers(db, "p1@test.local"))
    assert response.status_code == 200


# ---------- Reminder routes: API key only ----------

def test_reminders_need_the_api_key(client):
    assert client.get("/api/reminders/due").status_code == 401
    wrong = client.get("/api/reminders/due", headers={"X-API-Key": "wrong-key"})
    assert wrong.status_code == 401
    assert client.post("/api/reminders/sent", json={"appointment_id": 1}).status_code == 401


def test_reminders_with_key_return_a_list(client):
    response = client.get("/api/reminders/due", headers={"X-API-Key": Config.MAKE_API_KEY})
    assert response.status_code == 200
    assert response.get_json() == {"reminders": []}


def test_reminders_reject_a_bad_date(client):
    response = client.get("/api/reminders/due?date=not-a-date",
                          headers={"X-API-Key": Config.MAKE_API_KEY})
    assert response.status_code == 400


def test_marking_an_unknown_appointment_is_404(client):
    response = client.post("/api/reminders/sent", json={"appointment_id": 999},
                           headers={"X-API-Key": Config.MAKE_API_KEY})
    assert response.status_code == 404

    
from conftest import PASSWORD


def test_change_password_needs_the_right_current_password(client, login):
    response = client.post("/api/auth/change-password", headers=login("p1@test.local"),
                           json={"current_password": "wrong-password", "new_password": "BrandNew-Pass-1"})
    assert response.status_code == 400


def test_change_password_works_and_old_one_stops_working(client, login):
    response = client.post("/api/auth/change-password", headers=login("p1@test.local"),
                           json={"current_password": PASSWORD, "new_password": "BrandNew-Pass-1"})
    assert response.status_code == 200
    old = client.post("/api/auth/login", json={"email": "p1@test.local", "password": PASSWORD})
    new = client.post("/api/auth/login", json={"email": "p1@test.local", "password": "BrandNew-Pass-1"})
    assert old.status_code == 401 and new.status_code == 200