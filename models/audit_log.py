"""Lightweight audit log for important family cookbook actions."""

from datetime import datetime, timezone

from extensions import db


class AuditLog(db.Model):
    """Record of who performed sensitive actions."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(64), nullable=False)
    detail = db.Column(db.String(500), default="")
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user = db.relationship("User", backref=db.backref("audit_logs", lazy="dynamic"))
