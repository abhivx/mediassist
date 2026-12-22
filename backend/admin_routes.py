from flask import Blueprint, jsonify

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