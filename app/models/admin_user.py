"""后台管理员模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class AdminUser(db.Model):
    """后台管理员账户。"""

    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False, unique=True, index=True, comment="登录用户名")
    password_hash = db.Column(db.String(255), nullable=False, comment="密码哈希")

    # role 预留未来 RBAC（如 super_admin、secretary、reviewer）。
    role = db.Column(db.String(30), nullable=False, default="admin", comment="角色")
    is_active = db.Column(db.Boolean, nullable=False, default=True, comment="是否启用")

    last_login_at = db.Column(db.DateTime, nullable=True, comment="最近登录时间")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")

    announcements = db.relationship("Announcement", back_populates="creator", lazy="dynamic")
    logs = db.relationship("AuditLog", back_populates="admin", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<AdminUser id={self.id} username={self.username}>"
