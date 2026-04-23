"""文件上传相关工具函数。"""

from __future__ import annotations

import hashlib
import os
import zipfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    """判断文件后缀是否允许上传。"""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def _zip_kind(file_storage: FileStorage) -> str:
    """识别 ZIP 容器中的 Office 类型。"""
    stream = file_storage.stream
    stream.seek(0)
    try:
        with zipfile.ZipFile(stream) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile:
        return "invalid_zip"
    finally:
        stream.seek(0)

    if any(name.startswith("word/") for name in names):
        return "docx"
    if any(name.startswith("ppt/") for name in names):
        return "pptx"
    return "zip"


def sniff_submission_file_kind(file_storage: FileStorage) -> str:
    """通过文件头特征识别投稿附件类型。"""
    stream = file_storage.stream
    stream.seek(0)
    header = stream.read(4096)
    stream.seek(0)

    # PDF
    if header.startswith(b"%PDF-"):
        return "pdf"
    # Office 97-2003 二进制文档（doc / ppt）
    if header.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):
        return "ole"
    # ZIP 容器（docx / pptx / zip）
    if header.startswith(b"PK\x03\x04") or header.startswith(b"PK\x05\x06") or header.startswith(b"PK\x07\x08"):
        return _zip_kind(file_storage)

    return "unknown"


def validate_submission_file_signature(file_storage: FileStorage, filename: str) -> tuple[bool, str]:
    """校验投稿附件后缀与文件头是否一致。"""
    ext = (filename.rsplit(".", 1)[1].lower() if "." in filename else "")
    kind = sniff_submission_file_kind(file_storage)

    if ext == "pdf":
        return ((kind == "pdf"), ("ok" if kind == "pdf" else "文件内容与 .pdf 后缀不匹配。"))
    if ext in {"doc", "ppt"}:
        return ((kind == "ole"), ("ok" if kind == "ole" else f"文件内容与 .{ext} 后缀不匹配。"))
    if ext == "docx":
        return ((kind == "docx"), ("ok" if kind == "docx" else "文件内容与 .docx 后缀不匹配。"))
    if ext == "pptx":
        return ((kind == "pptx"), ("ok" if kind == "pptx" else "文件内容与 .pptx 后缀不匹配。"))
    if ext == "zip":
        ok = kind in {"zip", "docx", "pptx"}
        return (ok, ("ok" if ok else "文件内容与 .zip 后缀不匹配。"))

    return False, "未知文件类型。"


def save_submission_file(file_storage: FileStorage, upload_root: str) -> dict:
    """保存投稿附件到磁盘并返回元数据。

    返回字段：
    - original_name: 用户上传原文件名
    - stored_name: 系统随机文件名
    - stored_path: 绝对路径
    - file_ext: 后缀
    - file_size: 字节数
    - sha256: 文件摘要
    """
    original_name = file_storage.filename or ""
    safe_name = secure_filename(original_name)
    ext = safe_name.rsplit(".", 1)[1].lower()

    now = datetime.now()
    date_dir = Path(upload_root) / str(now.year) / f"{now.month:02d}"
    date_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}.{ext}"
    stored_path = date_dir / stored_name

    # 保存文件到磁盘。
    file_storage.save(stored_path)

    # 计算文件大小和哈希摘要，便于后续完整性校验。
    file_size = os.path.getsize(stored_path)
    sha256 = hashlib.sha256()
    with open(stored_path, "rb") as fp:
        for chunk in iter(lambda: fp.read(8192), b""):
            sha256.update(chunk)

    return {
        "original_name": original_name,
        "stored_name": stored_name,
        "stored_path": str(stored_path.resolve()),
        "file_ext": ext,
        "file_size": file_size,
        "sha256": sha256.hexdigest(),
    }
