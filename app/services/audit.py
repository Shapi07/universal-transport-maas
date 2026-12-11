"""Append audit events in the caller's transaction; never record pass tokens."""
from app.models import AuditLog


def record(db, actor_id, action, target_type, target_id, details=""):
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type,
                    target_id=target_id, details=details))
