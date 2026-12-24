import re
import sqlite3

from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from audit import log_action
from auth import create_token, login_required
from db import get_db

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))

    errors = []
    if len(full_name) < 2:
        errors.append("full_name is required")
    if not EMAIL_PATTERN.match(email):
        errors.append("a valid email is required")
    if len(password) < 8:
        errors.append("password must be at least 8 characters")
    if errors:
        return jsonify(error="; ".join(errors)), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (full_name, email, phone, password_hash) "
            "VALUES (?, ?, ?, ?)",
            (full_name, email, phone, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="An account with this email already exists"), 409

    log_action(cur.lastrowid, "register", "user", cur.lastrowid)
    return jsonify(message="Registration successful", user_id=cur.lastrowid), 201


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    user = get_db().execute(
        "SELECT id, full_name, email, role, password_hash FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Invalid email or password"), 401

    log_action(user["id"], "login", "user", user["id"])
    return jsonify(
        token=create_token(user["id"], user["role"]),
        user={
            "id": user["id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
        },
    )


@bp.get("/me")
@login_required()
def me():
    return jsonify(g.current_user)
@bp.get("/audit-log")
@login_required("admin")
def view_audit_log():
    limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
    source = request.args.get("source")

    query = (
        "SELECT a.id, a.created_at, a.action, a.entity, a.entity_id, "
        "a.details, a.source, u.full_name AS user "
        "FROM audit_log a LEFT JOIN users u ON u.id = a.user_id"
    )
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