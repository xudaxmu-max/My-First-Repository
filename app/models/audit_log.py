"""后台审计日志模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class AuditLog(db.Model):
    """记录后台关键操作，便于追踪与审计。"""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)

    admin_id = db.Column(db.Integer, db.ForeignKey("admin_users.id"), nullable=True, index=True, comment="操作人ID")
    action = db.Column(db.String(100), nullable=False, comment="动作名称")

    target_table = db.Column(db.String(100), nullable=True, comment="目标表")
    target_id = db.Column(db.String(50), nullable=True, comment="目标记录ID")
    detail = db.Column(db.Text, nullable=True, comment="操作详情")

    ip = db.Column(db.String(50), nullable=True, comment="来源IP")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="操作时间")

    admin = db.relationship("AdminUser", back_populates="logs")

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} action={self.action}>"
