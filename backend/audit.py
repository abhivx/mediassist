from db import get_db


def log_action(user_id, action, entity=None, entity_id=None, details=None):
    db = get_db()
    db.execute(
        "INSERT INTO audit_log (user_id, action, entity, entity_id, details) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, action, entity, entity_id, details),
    )
    db.commit()