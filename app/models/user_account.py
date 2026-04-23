"""前台用户账号模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class UserAccount(db.Model):
    """官网前台用户账号。

    说明：
    - 用于支持“登录/注册”统一入口中的普通参会用户认证。
    - 后台管理员账号仍使用 admin_users 表独立管理。
    """

    __tablename__ = "user_accounts"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(50), nullable=False, comment="姓名")
    gender = db.Column(db.String(10), nullable=True, comment="性别")
    organization = db.Column(db.String(200), nullable=True, comment="单位")
    phone = db.Column(db.String(30), nullable=True, index=True, comment="手机号")
    email = db.Column(db.String(120), nullable=False, unique=True, index=True, comment="邮箱（登录账号）")
    password_hash = db.Column(db.String(255), nullable=False, comment="密码哈希")
    is_active = db.Column(db.Boolean, nullable=False, default=True, comment="账号是否启用")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<UserAccount id={self.id} email={self.email}>"

