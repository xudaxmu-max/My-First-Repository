"""报名信息模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class Registration(db.Model):
    """参会报名表。

    对应前台“在线报名”页面字段。
    """

    __tablename__ = "registrations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, comment="报名人姓名")
    gender = db.Column(db.String(10), nullable=False, comment="性别")
    organization = db.Column(db.String(200), nullable=False, comment="学校/单位")
    identity = db.Column(db.String(20), nullable=False, comment="身份：硕士/博士/教师")
    phone = db.Column(db.String(30), nullable=False, comment="联系方式")
    email = db.Column(db.String(120), nullable=False, index=True, comment="邮箱")

    # 是否作报告与是否投稿，以布尔值存储，便于统计。
    is_speaker = db.Column(db.Boolean, nullable=False, default=False, comment="是否作报告")
    is_submitter = db.Column(db.Boolean, nullable=False, default=False, comment="是否投稿")

    remark = db.Column(db.Text, nullable=True, comment="备注信息")

    # status 预留后续审核流程（pending/confirmed/rejected）。
    status = db.Column(db.String(20), nullable=False, default="pending", comment="报名状态")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    # 一个人可扩展支持多篇投稿；首期业务可在前端限制为 1 篇。
    submissions = db.relationship("Submission", back_populates="registration", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Registration id={self.id} name={self.name}>"
