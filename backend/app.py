from flask import Flask, jsonify, request
from flask_cors import CORS
from auth_routes import bp as auth_bp
from admin_routes import bp as admin_bp
from appointments_routes import bp as appointments_bp

from config import Config
from db import close_db, get_db

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

app.teardown_appcontext(close_db)
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(appointments_bp)


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "MediAssist API"})


@app.route("/api/departments")
def list_departments():
    rows = get_db().execute(
        "SELECT id, name, description FROM departments ORDER BY name"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/api/doctors")
def list_doctors():
    department_id = request.args.get("department_id", type=int)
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
    query += " ORDER BY dep.name, d.full_name"
    rows = get_db().execute(query, params).fetchall()
    return jsonify([dict(row) for row in rows])


if __name__ == "__main__":
    app.run(debug=True, port=5000)