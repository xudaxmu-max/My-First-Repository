"""通知公告模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class Announcement(db.Model):
    """通知公告表。"""

    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, comment="公告标题")
    summary = db.Column(db.String(300), nullable=True, comment="摘要")
    content = db.Column(db.Text, nullable=False, comment="正文内容")

    # 状态：draft（草稿）/published（已发布）/archived（归档）
    status = db.Column(db.String(20), nullable=False, default="draft", index=True, comment="公告状态")
    is_top = db.Column(db.Boolean, nullable=False, default=False, comment="是否置顶")

    publish_at = db.Column(db.DateTime, nullable=True, comment="发布时间")

    created_by = db.Column(db.Integer, db.ForeignKey("admin_users.id"), nullable=True, comment="创建人ID")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    creator = db.relationship("AdminUser", back_populates="announcements")

    def __repr__(self) -> str:
        return f"<Announcement id={self.id} title={self.title}>"
