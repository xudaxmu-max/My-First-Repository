"""官网内容运营相关模型。

本文件包含：
1. 重要日期（ImportantDate）
2. 议题专题（Topic）
3. 常见问题（FaqItem）
4. 交通住宿（TravelInfo）
5. 首页模块配置（HomeSection）
6. 组织机构（OrganizerUnit）
"""

from __future__ import annotations

from datetime import datetime

from app.extensions import db


class ImportantDate(db.Model):
    """重要日期模型。"""

    __tablename__ = "important_dates"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, comment="事件标题")
    important_date = db.Column(db.Date, nullable=False, index=True, comment="日期")
    phase = db.Column(db.String(50), nullable=True, comment="阶段标签：征稿/录用/报到等")
    description = db.Column(db.Text, nullable=True, comment="补充说明")
    is_highlight = db.Column(db.Boolean, nullable=False, default=False, comment="是否高亮")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台显示")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<ImportantDate id={self.id} title={self.title}>"


class Topic(db.Model):
    """议题专题模型。"""

    __tablename__ = "topics"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, comment="议题名称")
    subtitle = db.Column(db.String(300), nullable=True, comment="议题副标题")
    description = db.Column(db.Text, nullable=False, comment="议题说明")
    cover_image_url = db.Column(db.String(500), nullable=True, comment="封面图URL或静态路径")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台显示")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<Topic id={self.id} title={self.title}>"


class FaqItem(db.Model):
    """常见问题模型。"""

    __tablename__ = "faq_items"

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(300), nullable=False, comment="问题")
    answer = db.Column(db.Text, nullable=False, comment="答案")
    category = db.Column(db.String(100), nullable=True, comment="分类")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台显示")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<FaqItem id={self.id} question={self.question[:16]}>"


class TravelInfo(db.Model):
    """交通与住宿信息模型。"""

    __tablename__ = "travel_infos"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, comment="信息标题")
    category = db.Column(db.String(50), nullable=False, default="交通", comment="分类：交通/住宿/提示")
    content = db.Column(db.Text, nullable=False, comment="详细内容")
    image_url = db.Column(db.String(500), nullable=True, comment="配图URL或静态路径")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台显示")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<TravelInfo id={self.id} title={self.title}>"


class HomeSection(db.Model):
    """首页模块配置模型。

    用于实现：
    - 模块开关
    - 模块排序
    - 标题/副标题改写
    """

    __tablename__ = "home_sections"

    id = db.Column(db.Integer, primary_key=True)
    section_key = db.Column(db.String(100), nullable=False, unique=True, index=True, comment="模块标识键")
    display_name = db.Column(db.String(100), nullable=False, comment="模块名称")
    title_override = db.Column(db.String(200), nullable=True, comment="标题覆盖")
    subtitle_override = db.Column(db.String(500), nullable=True, comment="副标题覆盖")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="模块排序")
    is_enabled = db.Column(db.Boolean, nullable=False, default=True, comment="是否启用")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<HomeSection id={self.id} key={self.section_key}>"


class OrganizerUnit(db.Model):
    """组织机构模型。

    用于维护：
    - 主办/承办/支持等机构信息
    - 首页与组织机构页的 Logo 展示
    """

    __tablename__ = "organizer_units"

    id = db.Column(db.Integer, primary_key=True)
    unit_name = db.Column(db.String(200), nullable=False, comment="单位全称")
    short_name = db.Column(db.String(50), nullable=True, comment="单位简称（用于徽标占位）")
    unit_role = db.Column(db.String(50), nullable=False, default="支持单位", comment="单位角色：主办/承办/支持等")
    description = db.Column(db.String(500), nullable=True, comment="补充说明")
    logo_url = db.Column(db.String(500), nullable=True, comment="单位 Logo 图地址（自动生成 WebP）")
    website_url = db.Column(db.String(300), nullable=True, comment="单位官网链接")
    sort_order = db.Column(db.Integer, nullable=False, default=100, comment="排序权重")
    is_visible = db.Column(db.Boolean, nullable=False, default=True, comment="是否前台显示")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )

    def __repr__(self) -> str:
        return f"<OrganizerUnit id={self.id} name={self.unit_name}>"
