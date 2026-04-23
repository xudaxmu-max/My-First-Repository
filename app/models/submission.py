"""投稿与投稿附件模型。"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class Submission(db.Model):
    """投稿主表。"""

    __tablename__ = "submissions"

    id = db.Column(db.Integer, primary_key=True)

    # 若投稿人先完成报名，可通过 registration_id 建立关联；
    # 首期不强制，故允许为空。
    registration_id = db.Column(
        db.Integer,
        db.ForeignKey("registrations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="关联报名记录ID",
    )

    author_name = db.Column(db.String(50), nullable=False, comment="作者姓名")
    organization = db.Column(db.String(200), nullable=False, comment="所在单位")
    phone = db.Column(db.String(30), nullable=False, comment="联系方式")
    email = db.Column(db.String(120), nullable=False, index=True, comment="邮箱")

    title = db.Column(db.String(300), nullable=False, comment="报告题目")
    research_direction = db.Column(db.String(120), nullable=False, comment="研究方向")
    abstract = db.Column(db.Text, nullable=False, comment="摘要内容")

    # topic_track 用于论坛议题归类，首期可选填。
    topic_track = db.Column(db.String(120), nullable=True, comment="议题归属")

    # review_status 预留给后续专家评审流程。
    review_status = db.Column(db.String(20), nullable=False, default="pending", comment="评审状态")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    registration = db.relationship("Registration", back_populates="submissions")
    files = db.relationship(
        "SubmissionFile",
        back_populates="submission",
        cascade="all, delete-orphan",
        lazy="joined",
    )

    def __repr__(self) -> str:
        return f"<Submission id={self.id} author={self.author_name}>"


class SubmissionFile(db.Model):
    """投稿附件表。

    说明：
    - 物理文件与数据库记录分离管理。
    - original_name 用于展示给管理员；stored_name/path 用于系统读取。
    """

    __tablename__ = "submission_files"

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(
        db.Integer,
        db.ForeignKey("submissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="所属投稿ID",
    )

    original_name = db.Column(db.String(255), nullable=False, comment="用户上传原始文件名")
    stored_name = db.Column(db.String(255), nullable=False, unique=True, comment="系统存储文件名")
    stored_path = db.Column(db.String(500), nullable=False, comment="系统存储绝对路径")
    file_ext = db.Column(db.String(20), nullable=False, comment="文件后缀")
    file_size = db.Column(db.Integer, nullable=False, comment="文件大小（字节）")
    sha256 = db.Column(db.String(64), nullable=False, comment="文件内容摘要")

    uploaded_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="上传时间")

    # 软删除标志：若未来启用回收站机制可使用该字段。
    is_deleted = db.Column(db.Boolean, nullable=False, default=False, comment="是否逻辑删除")

    submission = db.relationship("Submission", back_populates="files")

    def __repr__(self) -> str:
        return f"<SubmissionFile id={self.id} name={self.original_name}>"
