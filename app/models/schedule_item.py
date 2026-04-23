"""会议日程模型。"""

from __future__ import annotations

from datetime import date, datetime, time

from app.extensions import db


class ScheduleItem(db.Model):
    """会期日程条目。

    说明：
    - 支持“按天 + 时间段”方式管理。
    - 与具体页面呈现解耦，便于后续改版。
    """

    __tablename__ = "schedule_items"

    id = db.Column(db.Integer, primary_key=True)

    day_index = db.Column(db.Integer, nullable=False, index=True, comment="会期第几天（1开始）")
    date = db.Column(db.Date, nullable=True, comment="实际日期")

    # start/end 支持空值，以兼容“午休”“晚间”等非标准时间段。
    start_time = db.Column(db.Time, nullable=True, comment="开始时间")
    end_time = db.Column(db.Time, nullable=True, comment="结束时间")
    period_label = db.Column(db.String(50), nullable=False, comment="时间段标签")

    session_title = db.Column(db.String(300), nullable=False, comment="日程内容")
    session_type = db.Column(db.String(50), nullable=True, comment="类型：报告/茶歇/参访等")
    location = db.Column(db.String(200), nullable=True, comment="地点")

    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台可见")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return (
            f"<ScheduleItem id={self.id} day={self.day_index} period={self.period_label}"
            f" title={self.session_title}>"
        )
