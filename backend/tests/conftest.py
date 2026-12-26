import sqlite3
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from config import Config

PASSWORD = "Test-Password-123"
SCHEMA = Path(__file__).resolve().parent.parent / "schema.sql"

USERS = [
    ("Test Admin", "admin@test.local", "admin"),
    ("Test Patient One", "p1@test.local", "patient"),
    ("Test Patient Two", "p2@test.local", "patient"),
]


@pytest.fixture()
def flask_app(tmp_path, monkeypatch):
    """A fresh, empty database in a temporary folder for every test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(Config, "DATABASE_PATH", db_file)

    password_hash = generate_password_hash(PASSWORD)
    conn = sqlite3.connect(db_file)
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    for name, email, role in USERS:
        conn.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, role) "
            "VALUES (?, ?, '', ?, ?)",
            (name, email, password_hash, role),
        )
    conn.commit()
    conn.close()

    from app import app

    app.config.update(TESTING=True)
    return app


@pytest.fixture()
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture()
def db(flask_app):
    """Direct access to the temporary database, for setting up test data."""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


@pytest.fixture()
def login(client):
    """login("p1@test.local") -> headers with a real login token."""
    def do_login(email):
        response = client.post(
            "/api/auth/login", json={"email": email, "password": PASSWORD}
        )
        assert response.status_code == 200
        return {"Authorization": "Bearer " + response.get_json()["token"]}
    return do_login

@pytest.fixture()
def doctor(db):
    """One doctor who works Monday to Friday, 09:00 to 13:00."""
    dept_id = db.execute(
        "INSERT INTO departments (name, description) VALUES ('Test Department', 'for tests')"
    ).lastrowid
    doctor_id = db.execute(
        "INSERT INTO doctors (full_name, department_id, qualification) "
        "VALUES ('Dr. Test', ?, 'MD')", (dept_id,)
    ).lastrowid
    for day in range(5):
        db.execute(
            "INSERT INTO doctor_schedules (doctor_id, day_of_week, start_time, end_time) "
            "VALUES (?, ?, '09:00', '13:00')", (doctor_id, day)
        )
    db.commit()
    return doctor_id