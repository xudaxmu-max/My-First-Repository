"""数据库初始化脚本。

功能：
1. 创建所有数据表
2. 初始化默认管理员
3. 导入首批公告与日程示例数据（可用于联调）

使用：
    python scripts/init_db.py
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

# 将项目根目录加入 Python 路径，保证脚本可直接运行。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
import sys

sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.extensions import db
from app.models import (
    AdminUser,
    Announcement,
    FaqItem,
    HomeSection,
    ImportantDate,
    OrganizerUnit,
    ScheduleItem,
    Topic,
    TravelInfo,
)
from app.utils.home_sections import DEFAULT_HOME_SECTIONS


def infer_session_type(text: str) -> str:
    """根据内容推断日程类型，便于后续前端做颜色分类。"""
    if "茶歇" in text:
        return "茶歇"
    if "口头汇报" in text:
        return "口头汇报"
    if "海报" in text:
        return "海报"
    if "特邀报告" in text:
        return "特邀报告"
    if "参观" in text or "参访" in text:
        return "参访"
    if "开幕式" in text or "闭幕式" in text:
        return "仪式"
    if "圆桌" in text:
        return "圆桌讨论"
    if "报到" in text:
        return "报到"
    if "离会" in text:
        return "离会"
    return "其他"


def seed_admin() -> None:
    """初始化默认管理员账户。"""
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "Admin@123456")

    exists = AdminUser.query.filter_by(username=username).first()
    if exists:
        print(f"[跳过] 管理员 {username} 已存在")
        return

    admin = AdminUser(
        username=username,
        password_hash=generate_password_hash(password),
        role="admin",
        is_active=True,
    )
    db.session.add(admin)
    db.session.commit()
    print(f"[完成] 已创建管理员：{username}")


def seed_announcements() -> None:
    """导入首批示例公告。"""
    if Announcement.query.count() > 0:
        print("[跳过] 公告表已有数据")
        return

    now = datetime.now()
    items = [
        Announcement(
            title="首届论坛官网上线通知",
            summary="论坛官网已上线，报名与投稿通道同步开启。",
            content=(
                "各位老师、同学：\n\n"
                "首届海洋领域全国重点实验室研究生学术论坛官网现已上线。"
                "请参会人员在规定时间内完成报名与投稿，后续会务通知将通过官网公告栏持续更新。"
            ),
            status="published",
            is_top=True,
            publish_at=now,
        ),
        Announcement(
            title="关于报名与投稿材料准备的说明",
            summary="请按要求准备摘要与相关附件，确保信息完整。",
            content=(
                "报名与投稿前请准备以下材料：\n"
                "1. 个人基础信息（姓名、单位、联系方式）；\n"
                "2. 报告题目与摘要；\n"
                "3. 投稿附件（pdf/doc/docx/ppt/pptx/zip）。\n\n"
                "如有特殊情况，请在备注中说明。"
            ),
            status="published",
            is_top=False,
            publish_at=now - timedelta(days=1),
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print("[完成] 已写入示例公告")


def seed_schedule() -> None:
    """导入首版会议日程。

    数据来源：用户提供的《20260420 会议日程.xlsx》
    说明：
    - 按 Day1 ~ Day7 顺序写入。
    - 若单元格为空则跳过。
    """
    if ScheduleItem.query.count() > 0:
        print("[跳过] 日程表已有数据")
        return

    # 从 2026-07-13 开始，按天递增。
    start_date = date(2026, 7, 13)

    # 每行：时间段标签 + 7天内容。
    # 与原始 Excel 的 B~H 列对应。
    schedule_rows = [
        (
            "09:00-10:30",
            [
                "报到",
                "开幕式\n特邀报告1\n合影\n口头汇报（2）",
                "口头汇报（6）",
                "特邀报告2\n口头汇报（3）",
                "口头汇报（6）",
                "台海站参观",
                "离会",
            ],
        ),
        (
            "10:30-10:45",
            ["", "茶歇", "茶歇", "茶歇", "茶歇", "", ""],
        ),
        (
            "10:45-12:00",
            ["", "口头汇报（5）", "口头汇报（5）", "口头汇报（5）", "口头汇报（5）", "", ""],
        ),
        (
            "午休",
            ["", "", "", "", "", "", ""],
        ),
        (
            "14:00-15:30",
            [
                "",
                "口头汇报（6）",
                "口头汇报（6）",
                "口头汇报（6）",
                "口头汇报（2）\n圆桌讨论成果",
                "",
                "",
            ],
        ),
        (
            "15:30-15:45",
            ["", "茶歇", "茶歇", "茶歇", "（休息，组委会统计结果）", "", ""],
        ),
        (
            "15:45-17:30",
            ["", "海报交流", "海报交流", "口头汇报（3）\n师生面对面", "闭幕式", "", ""],
        ),
        (
            "晚间",
            ["破冰晚宴", "自由安排", "圆桌讨论（final）", "自由安排", "聚餐", "", ""],
        ),
        (
            "会后补充",
            ["理事会+组委会会议", "", "", "", "", "", ""],
        ),
    ]

    items = []
    sort_order = 10
    for period_label, daily_contents in schedule_rows:
        for idx, content in enumerate(daily_contents, start=1):
            text = (content or "").strip()
            if not text or text == "/":
                continue

            items.append(
                ScheduleItem(
                    day_index=idx,
                    date=start_date + timedelta(days=idx - 1),
                    start_time=None,
                    end_time=None,
                    period_label=period_label,
                    session_title=text,
                    session_type=infer_session_type(text),
                    location="厦门大学翔安校区",
                    sort_order=sort_order,
                    is_visible=True,
                )
            )
        sort_order += 10

    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入日程数据 {len(items)} 条")


def seed_important_dates() -> None:
    """导入重要日期示例数据。"""
    if ImportantDate.query.count() > 0:
        print("[跳过] 重要日期表已有数据")
        return

    items = [
        ImportantDate(
            title="征稿通知发布",
            important_date=date(2026, 4, 25),
            phase="征稿",
            description="官网开放投稿入口并发布征稿要求。",
            is_highlight=False,
            sort_order=10,
            is_visible=True,
        ),
        ImportantDate(
            title="投稿截止日期",
            important_date=date(2026, 6, 15),
            phase="投稿",
            description="请在截止前完成附件上传与信息确认。",
            is_highlight=True,
            sort_order=20,
            is_visible=True,
        ),
        ImportantDate(
            title="录用结果通知",
            important_date=date(2026, 6, 25),
            phase="录用",
            description="通过官网公告与邮件同步通知录用结果。",
            is_highlight=False,
            sort_order=30,
            is_visible=True,
        ),
        ImportantDate(
            title="线上报名截止",
            important_date=date(2026, 7, 5),
            phase="报名",
            description="所有参会者须在截止前完成报名。",
            is_highlight=True,
            sort_order=40,
            is_visible=True,
        ),
        ImportantDate(
            title="论坛报到日",
            important_date=date(2026, 7, 13),
            phase="会期",
            description="厦门大学翔安校区报到，领取会议资料。",
            is_highlight=False,
            sort_order=50,
            is_visible=True,
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入重要日期 {len(items)} 条")


def seed_topics() -> None:
    """导入议题专题示例数据。"""
    if Topic.query.count() > 0:
        print("[跳过] 议题专题表已有数据")
        return

    items = [
        Topic(
            title="海洋生物地球化学循环与地质过程",
            subtitle="Biogeochemistry & Geological Processes",
            description="围绕海洋关键元素循环、沉积过程及其环境响应机制展开交流。",
            cover_image_url="/static/assets/topics/topic-01.webp",
            sort_order=10,
            is_visible=True,
        ),
        Topic(
            title="生态系统功能、生物响应与环境效应",
            subtitle="Ecosystem Function & Environmental Responses",
            description="关注生态系统稳定性、生物过程与环境扰动之间的耦合关系。",
            cover_image_url="/static/assets/topics/topic-02.webp",
            sort_order=20,
            is_visible=True,
        ),
        Topic(
            title="海洋动力过程及海洋生态耦合模拟",
            subtitle="Ocean Dynamics & Coupled Modeling",
            description="探讨多尺度动力过程及其与生态系统演变的数值模拟研究。",
            cover_image_url="/static/assets/topics/topic-03.webp",
            sort_order=30,
            is_visible=True,
        ),
        Topic(
            title="陆海统筹智慧监测与环境治理",
            subtitle="Smart Monitoring & Integrated Governance",
            description="面向陆海协同治理场景，展示监测技术与决策支持方法。",
            cover_image_url="/static/assets/topics/topic-04.webp",
            sort_order=40,
            is_visible=True,
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入议题专题 {len(items)} 条")


def seed_faqs() -> None:
    """导入 FAQ 示例数据。"""
    if FaqItem.query.count() > 0:
        print("[跳过] FAQ 表已有数据")
        return

    items = [
        FaqItem(
            question="投稿附件支持哪些格式？",
            answer="支持 pdf/doc/docx/ppt/pptx/zip，单个文件大小不超过 20MB。",
            category="投稿",
            sort_order=10,
            is_visible=True,
        ),
        FaqItem(
            question="报名后信息填错可以修改吗？",
            answer="可以联系秘书组协助修改，后台支持组委会修正错误数据。",
            category="报名",
            sort_order=20,
            is_visible=True,
        ),
        FaqItem(
            question="会期是否收取注册费？",
            answer="论坛不收取注册费，在地食宿交通由主办方统一保障，往返差旅由参会者或单位承担。",
            category="会务",
            sort_order=30,
            is_visible=True,
        ),
        FaqItem(
            question="是否可以只参加海报展示？",
            answer="可根据组委会最终通知执行，部分硕士生可申请仅参与海报展示。",
            category="参会",
            sort_order=40,
            is_visible=True,
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入 FAQ {len(items)} 条")


def seed_travel_infos() -> None:
    """导入交通与住宿示例数据。"""
    if TravelInfo.query.count() > 0:
        print("[跳过] 交通住宿表已有数据")
        return

    items = [
        TravelInfo(
            title="厦门高崎机场至翔安校区",
            category="交通",
            content="建议乘坐出租车或网约车直达，约 40-60 分钟；也可地铁换乘公交到校。",
            image_url="/static/assets/map/airport-to-campus.webp",
            sort_order=10,
            is_visible=True,
        ),
        TravelInfo(
            title="厦门北站至翔安校区",
            category="交通",
            content="建议优先网约车；如使用公共交通，请预留充足换乘时间。",
            image_url="/static/assets/map/railway-to-campus.webp",
            sort_order=20,
            is_visible=True,
        ),
        TravelInfo(
            title="校内住宿安排说明",
            category="住宿",
            content="组委会将根据报名信息统筹住宿，具体房型与入住信息会在会前通知。",
            image_url="/static/assets/travel/stay-guide.webp",
            sort_order=30,
            is_visible=True,
        ),
        TravelInfo(
            title="参会温馨提示",
            category="提示",
            content="请随身携带有效身份证件、学生证/工作证，并留意天气变化准备轻便雨具。",
            image_url="",
            sort_order=40,
            is_visible=True,
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入交通住宿信息 {len(items)} 条")


def seed_organizer_units() -> None:
    """导入组织机构示例数据。"""
    if OrganizerUnit.query.count() > 0:
        print("[跳过] 组织机构表已有数据")
        return

    items = [
        OrganizerUnit(
            unit_name="海洋生物地球化学全国重点实验室",
            short_name="MEL",
            unit_role="主办单位",
            description="论坛主办单位",
            website_url="https://mel.xmu.edu.cn/",
            sort_order=10,
            is_visible=True,
        ),
        OrganizerUnit(
            unit_name="厦门大学海洋与地球学院",
            short_name="XMU",
            unit_role="承办单位",
            description="论坛承办单位",
            website_url="https://coe.xmu.edu.cn/",
            sort_order=20,
            is_visible=True,
        ),
        OrganizerUnit(
            unit_name="全国重点实验室研究生学术共同体",
            short_name="KL",
            unit_role="支持单位",
            description="协同支持与组织交流",
            website_url=None,
            sort_order=30,
            is_visible=True,
        ),
        OrganizerUnit(
            unit_name="论坛秘书组与青年学者组织委员会",
            short_name="2026",
            unit_role="会务组织",
            description="会务执行与协调",
            website_url=None,
            sort_order=40,
            is_visible=True,
        ),
    ]
    db.session.add_all(items)
    db.session.commit()
    print(f"[完成] 已写入组织机构 {len(items)} 条")


def seed_home_sections() -> None:
    """导入首页模块默认配置。"""
    if HomeSection.query.count() > 0:
        print("[跳过] 首页模块配置表已有数据")
        return

    for data in DEFAULT_HOME_SECTIONS:
        db.session.add(HomeSection(**data))
    db.session.commit()
    print(f"[完成] 已写入首页模块配置 {len(DEFAULT_HOME_SECTIONS)} 条")


def main() -> None:
    """脚本主流程。"""
    app = create_app()
    with app.app_context():
        db.create_all()
        print("[完成] 数据表创建完成")

        seed_admin()
        seed_announcements()
        seed_schedule()
        seed_important_dates()
        seed_topics()
        seed_faqs()
        seed_travel_infos()
        seed_organizer_units()
        seed_home_sections()

        print("\n初始化完成，可执行：python run.py")


if __name__ == "__main__":
    main()
