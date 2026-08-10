"""Audit logging helpers."""

from flask_login import current_user

from extensions import db
from models.audit_log import AuditLog


def log_action(action: str, detail: str = "") -> None:
    """Record an auditable action without logging sensitive data."""
    user_id = current_user.id if current_user.is_authenticated else None
    entry = AuditLog(
        user_id=user_id,
        action=action,
        detail=(detail or "")[:500],
    )
    db.session.add(entry)
    db.session.commit()
