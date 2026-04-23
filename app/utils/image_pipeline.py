"""后台素材上传流水线工具。

功能目标：
1. 统一校验图片后缀，避免各页面重复写校验逻辑。
2. 上传后自动生成 WebP 主图与缩略图。
3. 约定统一目录结构，便于后续做素材管理、清理与迁移。
4. 支持替换时删除旧文件，避免磁盘中残留过多历史图片。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def allowed_image_file(filename: str, allowed_extensions: set[str]) -> bool:
    """判断是否为允许上传的图片后缀。"""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def ensure_image_directories(module: str) -> dict[str, Path]:
    """确保某个素材模块的目录存在并返回目录映射。"""
    root = Path(current_app.config["IMAGE_UPLOAD_ROOT"])
    module_root = root / module
    dirs = {
        "module_root": module_root,
        "original": module_root / "original",
        "webp": module_root / "webp",
        "thumb": module_root / "thumb",
    }
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    return dirs


def _image_to_rgb(image: Image.Image) -> Image.Image:
    """将图片转换为适合 WebP 输出的 RGB 模式。"""
    if image.mode in {"RGB", "RGBA"}:
        # RGBA 先做白底合成，避免透明区域在某些浏览器中显示异常。
        if image.mode == "RGBA":
            background = Image.new("RGBA", image.size, (255, 255, 255, 255))
            image = Image.alpha_composite(background, image).convert("RGB")
        else:
            image = image.copy()
        return image
    return image.convert("RGB")


def _static_url_from_path(path: Path) -> str:
    """将绝对物理路径转换成 /static/... URL。"""
    static_root = Path(current_app.root_path) / "static"
    relative = path.resolve().relative_to(static_root.resolve())
    return f"/static/{relative.as_posix()}"


def _cleanup_fixed_basename(dirs: dict[str, Path], fixed_basename: str) -> None:
    """清理固定命名素材的旧文件（用于主视觉覆盖上传）。"""
    for folder, pattern in (
        ("original", f"{fixed_basename}.*"),
        ("webp", f"{fixed_basename}.webp"),
        ("thumb", f"{fixed_basename}_thumb.webp"),
    ):
        for file_path in dirs[folder].glob(pattern):
            if file_path.is_file():
                file_path.unlink(missing_ok=True)


def process_uploaded_image(
    *,
    file_storage: FileStorage,
    module: str,
    output_size: tuple[int, int] | None = None,
    thumb_size: tuple[int, int] | None = None,
    fixed_basename: str | None = None,
) -> dict[str, str]:
    """执行素材上传流水线并返回路径元数据。

    参数：
    - file_storage: Flask 接收到的文件对象
    - module: 模块名，用于区分图片目录（如 topics/travel/hero）
    - output_size: 主图限制尺寸（最大宽高），None 表示不缩放
    - thumb_size: 缩略图尺寸（会按该比例裁切）
    - fixed_basename: 固定文件名（适合主视觉图覆盖上传）
    """
    dirs = ensure_image_directories(module)

    original_filename = secure_filename(file_storage.filename or "")
    ext = original_filename.rsplit(".", 1)[1].lower()
    if fixed_basename:
        basename = fixed_basename
        _cleanup_fixed_basename(dirs, fixed_basename)
    else:
        basename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid4().hex[:10]}"

    original_path = dirs["original"] / f"{basename}.{ext}"
    webp_path = dirs["webp"] / f"{basename}.webp"
    thumb_path = dirs["thumb"] / f"{basename}_thumb.webp"

    # 先写入原图，保留素材底稿，便于后续重新生成不同尺寸。
    file_storage.stream.seek(0)
    file_storage.save(original_path)

    try:
        with Image.open(original_path) as image:
            rgb = _image_to_rgb(image)

            # 生成主图（等比缩放，不拉伸）。
            webp_image = rgb.copy()
            if output_size:
                webp_image.thumbnail(output_size, Image.Resampling.LANCZOS)
            webp_image.save(
                webp_path,
                "WEBP",
                quality=int(current_app.config["IMAGE_WEBP_QUALITY"]),
                method=6,
            )

            # 生成缩略图（先居中裁剪到统一比例，再输出 WEBP）。
            thumb_target = thumb_size or current_app.config["IMAGE_THUMB_SIZE"]
            thumb_image = ImageOps.fit(
                rgb,
                thumb_target,
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            thumb_image.save(
                thumb_path,
                "WEBP",
                quality=int(current_app.config["IMAGE_THUMB_QUALITY"]),
                method=6,
            )
    except (UnidentifiedImageError, OSError) as exc:
        # 处理失败时回滚本次写入，防止脏文件残留。
        original_path.unlink(missing_ok=True)
        webp_path.unlink(missing_ok=True)
        thumb_path.unlink(missing_ok=True)
        raise ValueError(f"图片处理失败：{exc}") from exc

    return {
        "module": module,
        "basename": basename,
        "original_url": _static_url_from_path(original_path),
        "webp_url": _static_url_from_path(webp_path),
        "thumb_url": _static_url_from_path(thumb_path),
    }


def delete_generated_asset_by_webp_url(webp_url: str | None) -> None:
    """根据已保存的主图 URL 删除该组素材（主图、缩略图、原图）。"""
    text = (webp_url or "").strip()
    if not text:
        return
    if not text.startswith("/static/uploads/media/") or not text.endswith(".webp"):
        return

    static_root = Path(current_app.root_path) / "static"
    webp_relative = text.removeprefix("/static/")
    webp_path = (static_root / webp_relative).resolve()

    # 仅允许删除 static 目录下文件，避免路径穿越。
    try:
        webp_path.relative_to(static_root.resolve())
    except ValueError:
        return

    if "webp" not in webp_path.parts:
        return

    basename = webp_path.stem
    module_root = webp_path.parent.parent
    thumb_path = module_root / "thumb" / f"{basename}_thumb.webp"
    original_dir = module_root / "original"

    webp_path.unlink(missing_ok=True)
    thumb_path.unlink(missing_ok=True)
    if original_dir.exists():
        for old_original in original_dir.glob(f"{basename}.*"):
            if old_original.is_file():
                old_original.unlink(missing_ok=True)
