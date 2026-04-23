"""邮箱验证码模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class EmailVerificationCode(db.Model):
    """邮箱验证码记录。

    说明：
    - purpose 区分验证码用途（register / reset_password）。
    - code_hash 保存验证码哈希，不直接存储明文验证码。
    """

    __tablename__ = "email_verification_codes"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, index=True, comment="接收邮箱")
    purpose = db.Column(db.String(30), nullable=False, index=True, comment="用途：register/reset_password")
    code_hash = db.Column(db.String(255), nullable=False, comment="验证码哈希")
    send_ip = db.Column(db.String(50), nullable=True, index=True, comment="发送来源IP")
    expires_at = db.Column(db.DateTime, nullable=False, index=True, comment="过期时间")
    is_used = db.Column(db.Boolean, nullable=False, default=False, comment="是否已使用")
    used_at = db.Column(db.DateTime, nullable=True, comment="使用时间")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True, comment="发送时间")

    def __repr__(self) -> str:
        return f"<EmailVerificationCode id={self.id} email={self.email} purpose={self.purpose}>"

