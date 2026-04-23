"""首页模块配置工具函数。"""

from __future__ import annotations

from app.extensions import db
from app.models import HomeSection

# 首页模块默认配置。section_key 将用于前台模板开关判断。
DEFAULT_HOME_SECTIONS = [
    {
        "section_key": "latest_announcements",
        "display_name": "最新公告",
        "title_override": "最新公告",
        "subtitle_override": "第一时间掌握会务动态与通知更新",
        "sort_order": 10,
        "is_enabled": True,
    },
    {
        "section_key": "schedule_preview",
        "display_name": "日程预览",
        "title_override": "日程预览",
        "subtitle_override": "按会期快速查看重点活动安排",
        "sort_order": 20,
        "is_enabled": True,
    },
    {
        "section_key": "important_dates",
        "display_name": "重要日期",
        "title_override": "重要日期",
        "subtitle_override": "关注各阶段关键时间节点",
        "sort_order": 30,
        "is_enabled": True,
    },
    {
        "section_key": "topics",
        "display_name": "议题专题",
        "title_override": "议题专题",
        "subtitle_override": "围绕海洋学科前沿方向组织交流",
        "sort_order": 40,
        "is_enabled": True,
    },
    {
        "section_key": "travel_and_faq",
        "display_name": "交通与答疑",
        "title_override": "交通与答疑",
        "subtitle_override": "获取参会出行、住宿与常见问题指引",
        "sort_order": 50,
        "is_enabled": True,
    },
    {
        "section_key": "organizers_strip",
        "display_name": "组织机构展示",
        "title_override": "主办与支持单位",
        "subtitle_override": "Organizers & Support",
        "sort_order": 60,
        "is_enabled": True,
    },
]


def ensure_home_sections() -> list[HomeSection]:
    """确保首页模块配置存在；若为空则自动初始化默认值。"""
    items = HomeSection.query.order_by(HomeSection.sort_order.asc(), HomeSection.id.asc()).all()
    existing_keys = {item.section_key for item in items}

    created = False
    for data in DEFAULT_HOME_SECTIONS:
        if data["section_key"] in existing_keys:
            continue
        db.session.add(HomeSection(**data))
        created = True

    if created:
        db.session.commit()

    return HomeSection.query.order_by(HomeSection.sort_order.asc(), HomeSection.id.asc()).all()
