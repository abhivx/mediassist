from flask import g

from db import get_db


def log_action(user_id, action, entity=None, entity_id=None, details=None):
    source = "agent" if getattr(g, "via_agent", False) else "web"
    db = get_db()
    db.execute(
        "INSERT INTO audit_log (user_id, action, entity, entity_id, details, source) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, action, entity, entity_id, details, source),
    )
    db.commit()