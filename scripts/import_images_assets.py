"""将 images 目录中的设计素材批量接入网站。

用途：
1. 导入首页主视觉、日程背景、交通地图、公告封面、校园图、议题封面。
2. 自动输出 WebP 与缩略图（复用站内图片流水线）。
3. 自动回填议题与交通住宿表中的图片字段，避免手工维护链接。

使用：
    python scripts/import_images_assets.py
"""

from __future__ import annotations

from pathlib import Path

from werkzeug.datastructures import FileStorage

# 将项目根目录加入 Python 路径，保证脚本可直接运行。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
import sys

sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.extensions import db
from app.models import Topic, TravelInfo
from app.utils.image_pipeline import process_uploaded_image

IMAGES_DIR = PROJECT_ROOT / "images"


def _import_fixed_image(
    *,
    source_filename: str,
    module: str,
    fixed_basename: str,
    output_size: tuple[int, int] | None = None,
    thumb_size: tuple[int, int] | None = None,
) -> str | None:
    """导入单张图片并返回主图 URL。"""
    source_path = IMAGES_DIR / source_filename
    if not source_path.exists():
        print(f"[跳过] 未找到文件：{source_filename}")
        return None

    with source_path.open("rb") as fp:
        storage = FileStorage(stream=fp, filename=source_path.name)
        meta = process_uploaded_image(
            file_storage=storage,
            module=module,
            output_size=output_size,
            thumb_size=thumb_size,
            fixed_basename=fixed_basename,
        )
    print(f"[完成] 导入 {source_filename} -> {meta['webp_url']}")
    return meta["webp_url"]


def _import_series(
    *,
    source_prefix: str,
    module: str,
    target_prefix: str,
    count: int,
    output_size: tuple[int, int] | None = None,
    thumb_size: tuple[int, int] | None = None,
) -> list[str]:
    """导入序列图片并返回 URL 列表。"""
    urls: list[str] = []
    for idx in range(1, count + 1):
        source_name = f"{source_prefix}_{idx}.png"
        target_name = f"{target_prefix}-{idx}"
        url = _import_fixed_image(
            source_filename=source_name,
            module=module,
            fixed_basename=target_name,
            output_size=output_size,
            thumb_size=thumb_size,
        )
        if url:
            urls.append(url)
    return urls


def _update_topic_covers(topic_cover_urls: list[str]) -> None:
    """按排序顺序将导入图绑定到议题专题。"""
    if not topic_cover_urls:
        print("[跳过] 无议题封面可回填")
        return

    topics = Topic.query.order_by(Topic.sort_order.asc(), Topic.id.asc()).all()
    for idx, item in enumerate(topics):
        if idx >= len(topic_cover_urls):
            break
        item.cover_image_url = topic_cover_urls[idx]
        print(f"[完成] 议题封面回填：{item.title} -> {topic_cover_urls[idx]}")
    db.session.commit()


def _update_travel_images(campus_photo_urls: list[str]) -> None:
    """按排序顺序将校园图绑定到交通住宿条目。"""
    if not campus_photo_urls:
        print("[跳过] 无校园图可回填交通住宿")
        return

    items = TravelInfo.query.order_by(TravelInfo.sort_order.asc(), TravelInfo.id.asc()).all()
    for idx, item in enumerate(items):
        if idx >= len(campus_photo_urls):
            break
        item.image_url = campus_photo_urls[idx]
        print(f"[完成] 交通住宿配图回填：{item.title} -> {campus_photo_urls[idx]}")
    db.session.commit()


def main() -> None:
    """脚本主流程。"""
    if not IMAGES_DIR.exists():
        print(f"[错误] 未找到素材目录：{IMAGES_DIR}")
        return

    app = create_app()
    with app.app_context():
        # 首页主视觉（当前生效图）。
        _import_fixed_image(
            source_filename="ocean_forum_banner_main.png",
            module="hero",
            fixed_basename="home-hero",
            output_size=(1920, 1080),
            thumb_size=(480, 270),
        )

        # 预留三张轮播主视觉（后续可在后台做切换配置）。
        _import_fixed_image(
            source_filename="ocean_forum_banner_main.png",
            module="hero",
            fixed_basename="home-hero-a",
            output_size=(1920, 1080),
            thumb_size=(480, 270),
        )
        _import_fixed_image(
            source_filename="ocean_forum_slider_1.png",
            module="hero",
            fixed_basename="home-hero-b",
            output_size=(1920, 1080),
            thumb_size=(480, 270),
        )
        _import_fixed_image(
            source_filename="ocean_forum_slider_2.png",
            module="hero",
            fixed_basename="home-hero-c",
            output_size=(1920, 1080),
            thumb_size=(480, 270),
        )

        # 日程背景与交通地图。
        _import_fixed_image(
            source_filename="ocean_forum_schedule.png",
            module="schedule",
            fixed_basename="schedule-bg",
            output_size=(1600, 900),
            thumb_size=(480, 270),
        )
        _import_fixed_image(
            source_filename="ocean_forum_map.png",
            module="map",
            fixed_basename="venue-map",
            output_size=(2000, 1400),
            thumb_size=(600, 420),
        )

        # 公告封面、校园图、议题图序列导入。
        _import_series(
            source_prefix="ocean_forum_news",
            module="news",
            target_prefix="news-cover",
            count=5,
            output_size=(1200, 675),
            thumb_size=(480, 270),
        )
        campus_urls = _import_series(
            source_prefix="ocean_forum_photo",
            module="campus",
            target_prefix="campus-photo",
            count=5,
            output_size=(1600, 900),
            thumb_size=(480, 270),
        )
        topic_urls = _import_series(
            source_prefix="ocean_forum_topic",
            module="topics",
            target_prefix="topic-cover",
            count=5,
            output_size=(1200, 900),
            thumb_size=(480, 360),
        )

        # 绑定到数据库内容条目。
        _update_topic_covers(topic_urls)
        _update_travel_images(campus_urls)

        print("\n素材导入完成。")


if __name__ == "__main__":
    main()
