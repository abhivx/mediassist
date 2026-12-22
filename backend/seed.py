import sqlite3
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from config import Config
from init_db import init_db

DEPARTMENTS = [
    ("Cardiology", "Heart and blood vessel care"),
    ("Pediatrics", "Health care for children"),
    ("Dermatology", "Skin, hair and nail care"),
    ("Orthopedics", "Bones, joints and muscles"),
    ("General Medicine", "First point of care for adults"),
    ("Neurology", "Brain and nervous system care"),
]

DOCTORS = [
    ("Dr. Anita Rao", "Cardiology", "MD, DM Cardiology"),
    ("Dr. Vikram Menon", "Cardiology", "MD, DNB Cardiology"),
    ("Dr. Sara Thomas", "Pediatrics", "MD Pediatrics"),
    ("Dr. Rahul Nair", "Pediatrics", "MD, DCH"),
    ("Dr. Meera Iyer", "Dermatology", "MD Dermatology"),
    ("Dr. Arjun Pillai", "Orthopedics", "MS Orthopedics"),
    ("Dr. Fatima Khan", "General Medicine", "MBBS, MD"),
    ("Dr. Suresh Kumar", "General Medicine", "MBBS, MD"),
    ("Dr. Priya Das", "Neurology", "MD, DM Neurology"),
]

PATIENTS = [
    ("Aarav Sharma", "aarav@example.com", "9000000001"),
    ("Diya Menon", "diya@example.com", "9000000002"),
    ("Kabir Singh", "kabir@example.com", "9000000003"),
    ("Isha Nair", "isha@example.com", "9000000004"),
    ("Rohan Das", "rohan@example.com", "9000000005"),
]

# (patient index, doctor index, days from today, status, reason)
APPOINTMENTS = [
    (0, 0, -14, "completed", "Routine heart check"),
    (0, 6, 3, "booked", "General follow-up"),
    (1, 2, -7, "completed", "Child vaccination"),
    (1, 2, 5, "booked", "Vaccination follow-up"),
    (2, 4, 2, "booked", "Skin allergy review"),
    (3, 5, -3, "cancelled", "Knee pain consultation"),
    (4, 7, 1, "booked", "General check-up"),
]


def seed():
    init_db()
    conn = sqlite3.connect(Config.DATABASE_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0] > 0:
            print("Database already has data. Delete mediassist.db to reseed.")
            return

        dept_ids = {}
        for name, description in DEPARTMENTS:
            cur = conn.execute(
                "INSERT INTO departments (name, description) VALUES (?, ?)",
                (name, description),
            )
            dept_ids[name] = cur.lastrowid

        doctor_ids = []
        doctor_start = {}
        for i, (name, dept, qualification) in enumerate(DOCTORS):
            cur = conn.execute(
                "INSERT INTO doctors (full_name, department_id, qualification) "
                "VALUES (?, ?, ?)",
                (name, dept_ids[dept], qualification),
            )
            doc_id = cur.lastrowid
            doctor_ids.append(doc_id)
            start, end = ("09:00", "13:00") if i % 2 == 0 else ("14:00", "18:00")
            doctor_start[doc_id] = start
            for day in range(5):
                conn.execute(
                    "INSERT INTO doctor_schedules "
                    "(doctor_id, day_of_week, start_time, end_time) "
                    "VALUES (?, ?, ?, ?)",
                    (doc_id, day, start, end),
                )

        conn.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, role) "
            "VALUES (?, ?, ?, ?, 'admin')",
            ("Hospital Admin", "admin@mediassist.test", "9000000000",
             generate_password_hash("Admin@123")),
        )

        patient_ids = []
        for name, email, phone in PATIENTS:
            cur = conn.execute(
                "INSERT INTO users (full_name, email, phone, password_hash) "
                "VALUES (?, ?, ?, ?)",
                (name, email, phone, generate_password_hash("Patient@123")),
            )
            patient_ids.append(cur.lastrowid)

        today = date.today()
        for p_idx, d_idx, offset, status, reason in APPOINTMENTS:
            day = today + timedelta(days=offset)
            step = 1 if offset >= 0 else -1
            while day.weekday() > 4:
                day += timedelta(days=step)
            doc_id = doctor_ids[d_idx]
            conn.execute(
                "INSERT INTO appointments "
                "(patient_id, doctor_id, appointment_date, start_time, status, reason) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (patient_ids[p_idx], doc_id, day.isoformat(),
                 doctor_start[doc_id], status, reason),
            )

        conn.commit()
        print(f"Seeded {len(DEPARTMENTS)} departments, {len(DOCTORS)} doctors, "
              f"{len(PATIENTS) + 1} users, {len(APPOINTMENTS)} appointments.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed()