"""站点视觉素材读取工具。

说明：
- 该模块负责读取固定命名的静态视觉素材（主视觉、公告封面、校园图等）。
- 素材由导入脚本统一写入 app/static/uploads/media/... 目录。
"""

from __future__ import annotations

from pathlib import Path

from flask import current_app

# 首页主视觉素材采用固定命名，便于前台直接读取。
HOME_HERO_WEBP_REL = Path("uploads/media/hero/webp/home-hero.webp")
HOME_HERO_THUMB_REL = Path("uploads/media/hero/thumb/home-hero_thumb.webp")

# 视觉资产固定命名约定。
SCHEDULE_BG_WEBP_REL = Path("uploads/media/schedule/webp/schedule-bg.webp")
TRAVEL_MAP_WEBP_REL = Path("uploads/media/map/webp/venue-map.webp")


def _to_static_url(path: Path) -> str:
    """将 static 子路径转换成 URL。"""
    static_root = Path(current_app.root_path) / "static"
    relative = path.resolve().relative_to(static_root.resolve())
    return f"/static/{relative.as_posix()}"


def _get_fixed_visual(*, webp_rel: Path, thumb_rel: Path | None = None) -> dict[str, str | bool]:
    """读取固定命名图片资源。"""
    static_root = Path(current_app.root_path) / "static"
    webp_path = static_root / webp_rel
    if not webp_path.exists():
        return {"exists": False, "webp_url": "", "thumb_url": ""}

    version = int(webp_path.stat().st_mtime)
    webp_url = f"{_to_static_url(webp_path)}?v={version}"

    thumb_url = ""
    if thumb_rel:
        thumb_path = static_root / thumb_rel
        if thumb_path.exists():
            thumb_url = f"{_to_static_url(thumb_path)}?v={version}"

    return {"exists": True, "webp_url": webp_url, "thumb_url": thumb_url}


def get_home_hero_visual() -> dict[str, str | bool]:
    """读取首页主视觉素材信息。

    返回字段：
    - exists: 是否存在主视觉图
    - webp_url: 主图 URL（带版本参数，防止浏览器缓存旧图）
    - thumb_url: 缩略图 URL（若存在）
    """
    return _get_fixed_visual(webp_rel=HOME_HERO_WEBP_REL, thumb_rel=HOME_HERO_THUMB_REL)


def get_schedule_background_visual() -> dict[str, str | bool]:
    """读取日程页背景图。"""
    return _get_fixed_visual(webp_rel=SCHEDULE_BG_WEBP_REL)


def get_travel_map_visual() -> dict[str, str | bool]:
    """读取交通住宿页地图图。"""
    return _get_fixed_visual(webp_rel=TRAVEL_MAP_WEBP_REL)


def _get_sequential_visual_urls(*, module: str, basename_prefix: str, max_count: int = 8) -> list[str]:
    """按固定序号扫描可用图，如 news-cover-1.webp ..."""
    static_root = Path(current_app.root_path) / "static"
    urls: list[str] = []
    for idx in range(1, max_count + 1):
        file_path = static_root / "uploads" / "media" / module / "webp" / f"{basename_prefix}-{idx}.webp"
        if not file_path.exists():
            continue
        version = int(file_path.stat().st_mtime)
        urls.append(f"{_to_static_url(file_path)}?v={version}")
    return urls


def get_news_cover_urls(max_count: int = 8) -> list[str]:
    """读取公告封面图列表。"""
    return _get_sequential_visual_urls(module="news", basename_prefix="news-cover", max_count=max_count)


def get_campus_photo_urls(max_count: int = 12) -> list[str]:
    """读取校园图列表。"""
    return _get_sequential_visual_urls(module="campus", basename_prefix="campus-photo", max_count=max_count)
