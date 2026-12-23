import datetime as dt
import hmac
from functools import wraps

import jwt
from flask import g, jsonify, request

from config import Config
from db import get_db

TOKEN_HOURS = 8
AGENT_TOKEN_MINUTES = 15


def create_token(user_id, role):
    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + dt.timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")


def create_agent_token(user_id):
    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": "patient",
        "scope": "agent",
        "iat": now,
        "exp": now + dt.timedelta(minutes=AGENT_TOKEN_MINUTES),
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")


def decode_token(token):
    return jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])


def api_key_is_valid():
    supplied = request.headers.get("X-API-Key", "")
    return hmac.compare_digest(
        supplied.encode("utf-8"), Config.MAKE_API_KEY.encode("utf-8")
    )


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return jsonify(error="Missing or invalid Authorization header"), 401
            try:
                payload = decode_token(header[7:])
            except jwt.ExpiredSignatureError:
                return jsonify(error="Token expired, please log in again"), 401
            except jwt.InvalidTokenError:
                return jsonify(error="Invalid token"), 401

            via_agent = payload.get("scope") == "agent"
            if via_agent and not api_key_is_valid():
                return jsonify(error="Missing or invalid API key"), 401

            user = get_db().execute(
                "SELECT id, full_name, email, role FROM users WHERE id = ?",
                (int(payload["sub"]),),
            ).fetchone()
            if user is None:
                return jsonify(error="User no longer exists"), 401
            if via_agent and user["role"] != "patient":
                return jsonify(error="Agent access is limited to patient accounts"), 403
            if role and user["role"] != role:
                return jsonify(error="You are not allowed to do this"), 403

            g.current_user = dict(user)
            g.via_agent = via_agent
            return view(*args, **kwargs)

        return wrapper

    return decorator