import getpass
import sqlite3

from werkzeug.security import generate_password_hash

from config import Config

MIN_LENGTH = 10


def ask(label):
    while True:
        first = getpass.getpass(f"New {label} password (min {MIN_LENGTH} characters): ")
        if len(first) < MIN_LENGTH:
            print("Too short, try again.")
            continue
        second = getpass.getpass("Type it again: ")
        if first != second:
            print("They did not match, try again.")
            continue
        return first


admin_password = ask("ADMIN")
patient_password = ask("demo PATIENT")

conn = sqlite3.connect(Config.DATABASE_PATH)
admins = conn.execute(
    "UPDATE users SET password_hash = ? WHERE role = 'admin'",
    (generate_password_hash(admin_password),),
).rowcount
patients = conn.execute(
    "UPDATE users SET password_hash = ? WHERE role = 'patient' AND email LIKE '%@example.com'",
    (generate_password_hash(patient_password),),
).rowcount
conn.commit()
conn.close()

print(f"Updated {admins} admin account(s) and {patients} demo patient account(s).")