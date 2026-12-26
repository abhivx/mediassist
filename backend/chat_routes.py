import datetime

import requests
from flask import Blueprint, g, jsonify, request

from audit import log_action
from auth import create_agent_token, login_required
from config import Config
from db import get_db

bp = Blueprint("chat", __name__, url_prefix="/api")

MAX_MESSAGE_LENGTH = 1000


@bp.post("/chat")
@login_required("patient")
def chat():
    # The agent must never be able to start chats on its own.
    if g.via_agent:
        return jsonify(error="Not allowed"), 403

    if not Config.MAKE_WEBHOOK_URL or not Config.PUBLIC_API_URL:
        return jsonify(error="Chat is not configured"), 503
    

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify(error="message is required"), 400
    
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify(error=f"message must be at most {MAX_MESSAGE_LENGTH} characters"), 400

    user = g.current_user
    # One conversation thread per patient per day, so the agent's memory
    # stays short and never mixes patients.
    session_id = f"patient-{user['id']}-{datetime.date.today().isoformat()}"

    agent_token = create_agent_token(user["id"])
    payload = {
        "session_id": session_id,
        "message": message,
        "agent_token": agent_token,
        "auth_header": f"Bearer {agent_token}",
        "api_base": Config.PUBLIC_API_URL.rstrip("/"),
        "patient_name": user["full_name"],
    }
    

    try:
        headers = {}
        if Config.MAKE_WEBHOOK_KEY:
            headers["x-make-apikey"] = Config.MAKE_WEBHOOK_KEY
        response = requests.post(Config.MAKE_WEBHOOK_URL, json=payload, headers=headers, timeout=45)
    except requests.Timeout:
        return jsonify(error="The assistant took too long to answer. Please try again."), 504
    except requests.RequestException:
        return jsonify(error="The assistant is unavailable right now."), 502

    if response.status_code != 200:
        return jsonify(error="The assistant is unavailable right now."), 502

    response.encoding = "utf-8"
    reply = response.text.strip()
    if not reply:
        return jsonify(error="The assistant sent an empty answer."), 502

    db = get_db()
    db.execute(
        "INSERT INTO chat_messages (user_id, session_id, role, message) VALUES (?, ?, 'patient', ?)",
        (user["id"], session_id, message),
    )
    
    db.execute(
        "INSERT INTO chat_messages (user_id, session_id, role, message) VALUES (?, ?, 'assistant', ?)",
        (user["id"], session_id, reply),
    )
    db.commit()

    log_action(user["id"], "chat_message", "chat")
    return jsonify(reply=reply)
@bp.get("/chat/history")
@login_required("patient")
def chat_history():
    if g.via_agent:
        return jsonify(error="Not allowed"), 403

    limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
    rows = get_db().execute(
        "SELECT role, message, created_at FROM ("
        "  SELECT id, role, message, created_at FROM chat_messages"
        "  WHERE user_id = ? ORDER BY id DESC LIMIT ?"
        ") ORDER BY id ASC",
        (g.current_user["id"], limit),
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@bp.delete("/chat/history")
@login_required("patient")
def clear_chat_history():
    if g.via_agent:
        return jsonify(error="Not allowed"), 403

    db = get_db()
    db.execute("DELETE FROM chat_messages WHERE user_id = ?", (g.current_user["id"],))
    db.commit()
    log_action(g.current_user["id"], "clear_chat_history", "chat")
    return jsonify(message="Chat history cleared")