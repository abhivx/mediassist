from flask import Flask, jsonify, request
from flask_cors import CORS
from auth_routes import bp as auth_bp
from admin_routes import bp as admin_bp
from appointments_routes import bp as appointments_bp
from pathlib import Path
from config import Config
from db import close_db, get_db
from agent_routes import bp as agent_bp
from chat_routes import bp as chat_bp
from flask import request
from reminder_routes import bp as reminder_bp
import os

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

app.teardown_appcontext(close_db)
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(appointments_bp)
app.register_blueprint(chat_bp)
app.register_blueprint(agent_bp)
app.register_blueprint(reminder_bp)

@app.before_request
def debug_agent_requests():
    if request.path.startswith("/api/agent"):
        with open("debug.log", "a", encoding="utf-8") as f:
            f.write(f"{request.method} {request.path} query={request.query_string.decode()} body={request.get_data(as_text=True)}\n")




@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "MediAssist API"})

@app.route("/")
def home():
    return app.send_static_file("index.html")


@app.route("/api/departments")
def list_departments():
    rows = get_db().execute(
        "SELECT id, name, description FROM departments ORDER BY name"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/api/doctors")
def list_doctors():
    department_id = request.args.get("department_id", type=int)
    department_name = request.args.get("department", "").strip()
    search = request.args.get("q", "").strip()

    query = (
        "SELECT d.id, d.full_name, d.qualification, "
        "dep.id AS department_id, dep.name AS department "
        "FROM doctors d JOIN departments dep ON dep.id = d.department_id "
        "WHERE d.is_active = 1"
    )
    params = []
    if department_id is not None:
        query += " AND d.department_id = ?"
        params.append(department_id)
    if department_name:
        query += " AND dep.name = ? COLLATE NOCASE"
        params.append(department_name)
    if search:
        query += " AND d.full_name LIKE ?"
        params.append("%" + search + "%")
    query += " ORDER BY dep.name, d.full_name"

    rows = get_db().execute(query, params).fetchall()
    return jsonify([dict(row) for row in rows])

@app.errorhandler(500)
def server_error(error):
    return jsonify(error="Something went wrong on the server"), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=5000)