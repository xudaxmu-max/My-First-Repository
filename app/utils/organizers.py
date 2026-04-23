"""组织机构数据工具。"""

from __future__ import annotations

from app.extensions import db
from app.models import OrganizerUnit

# 组织机构默认数据。
DEFAULT_ORGANIZER_UNITS = [
    {
        "unit_name": "海洋生物地球化学全国重点实验室",
        "short_name": "MEL",
        "unit_role": "主办单位",
        "description": "论坛主办单位",
        "website_url": "https://mel.xmu.edu.cn/",
        "sort_order": 10,
        "is_visible": True,
    },
    {
        "unit_name": "厦门大学海洋与地球学院",
        "short_name": "XMU",
        "unit_role": "承办单位",
        "description": "论坛承办单位",
        "website_url": "https://coe.xmu.edu.cn/",
        "sort_order": 20,
        "is_visible": True,
    },
    {
        "unit_name": "全国重点实验室研究生学术共同体",
        "short_name": "KL",
        "unit_role": "支持单位",
        "description": "协同支持与组织交流",
        "website_url": None,
        "sort_order": 30,
        "is_visible": True,
    },
    {
        "unit_name": "论坛秘书组与青年学者组织委员会",
        "short_name": "2026",
        "unit_role": "会务组织",
        "description": "会务执行与协调",
        "website_url": None,
        "sort_order": 40,
        "is_visible": True,
    },
]


def ensure_organizer_units() -> list[OrganizerUnit]:
    """确保组织机构表与默认数据存在。"""
    OrganizerUnit.__table__.create(bind=db.engine, checkfirst=True)

    items = OrganizerUnit.query.order_by(OrganizerUnit.sort_order.asc(), OrganizerUnit.id.asc()).all()
    if items:
        return items

    for data in DEFAULT_ORGANIZER_UNITS:
        db.session.add(OrganizerUnit(**data))
    db.session.commit()

    return OrganizerUnit.query.order_by(OrganizerUnit.sort_order.asc(), OrganizerUnit.id.asc()).all()
