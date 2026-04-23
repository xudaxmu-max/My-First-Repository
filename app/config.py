"""项目配置模块。"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any


# 项目根目录（.../首届海洋论坛官网）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# instance 目录用于存放数据库等运行时数据。
INSTANCE_DIR = PROJECT_ROOT / "instance"


def _env_bool(name: str, default: bool = False) -> bool:
    """读取布尔环境变量。"""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _load_mail_providers_from_env() -> dict[str, dict[str, Any]]:
    """从环境变量读取多 SMTP 发件池配置。

    配置格式：
    - MAIL_PROVIDERS=qq,school,backup
    - MAIL_PROVIDER_QQ_HOST=...
    - MAIL_PROVIDER_QQ_PORT=465
    - MAIL_PROVIDER_QQ_USERNAME=...
    - MAIL_PROVIDER_QQ_PASSWORD=...
    - MAIL_PROVIDER_QQ_FROM=...
    - MAIL_PROVIDER_QQ_USE_TLS=false
    """
    providers: dict[str, dict[str, Any]] = {}
    raw = os.getenv("MAIL_PROVIDERS", "").strip()
    if not raw:
        return providers

    provider_names = [name.strip() for name in raw.split(",") if name.strip()]
    for name in provider_names:
        env_prefix = f"MAIL_PROVIDER_{name.upper()}"
        provider = {
            "host": os.getenv(f"{env_prefix}_HOST", "").strip(),
            "port": int(os.getenv(f"{env_prefix}_PORT", "465")),
            "username": os.getenv(f"{env_prefix}_USERNAME", "").strip(),
            "password": os.getenv(f"{env_prefix}_PASSWORD", "").strip(),
            "from": os.getenv(f"{env_prefix}_FROM", "").strip(),
            "use_tls": _env_bool(f"{env_prefix}_USE_TLS", False),
        }
        providers[name] = provider

    return providers


def _resolve_secret_key() -> str:
    """解析 SECRET_KEY，生产环境必须显式配置。"""
    env = os.getenv("FLASK_ENV", "development").strip().lower()
    key = os.getenv("SECRET_KEY", "").strip()
    if env == "production" and not key:
        raise RuntimeError("生产环境必须设置 SECRET_KEY 环境变量。")
    # 非生产环境允许自动生成随机密钥，避免默认弱密钥。
    return key or secrets.token_hex(32)


class BaseConfig:
    """基础配置。

    说明：
    - 该类定义了开发与生产环境共享的默认配置。
    - 具体环境可继承后按需覆盖。
    """

    # SECRET_KEY 用于会话签名、CSRF 等安全场景。
    SECRET_KEY = _resolve_secret_key()

    # 首期默认 SQLite，路径位于 instance/forum.db。
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'forum.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # 上传大小限制：20MB。
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024

    # 投稿附件物理存储目录。
    UPLOAD_FOLDER = (PROJECT_ROOT / "uploads" / "submissions").as_posix()

    # 允许上传的附件后缀（统一小写）。
    ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "zip"}

    # 网站素材上传目录（主视觉图、封面图等）。
    _IMAGE_UPLOAD_ROOT_DEFAULT = (PROJECT_ROOT / "app" / "static" / "uploads" / "media").as_posix()
    IMAGE_UPLOAD_ROOT = (os.getenv("IMAGE_UPLOAD_ROOT", "").strip() or _IMAGE_UPLOAD_ROOT_DEFAULT)
    IMAGE_ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    # 主图默认最大尺寸（等比缩放，不拉伸）。
    IMAGE_MAIN_SIZE = (1600, 900)
    # 缩略图默认尺寸（按比例裁切）。
    IMAGE_THUMB_SIZE = (480, 270)
    IMAGE_WEBP_QUALITY = int(os.getenv("IMAGE_WEBP_QUALITY", "84"))
    IMAGE_THUMB_QUALITY = int(os.getenv("IMAGE_THUMB_QUALITY", "82"))

    # 后台分页默认条数。
    ADMIN_PAGE_SIZE = 20

    # 邮件服务配置（用于验证码发送）。
    MAIL_HOST = os.getenv("MAIL_HOST", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "465"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "false").lower() == "true"
    # 开发模式可开启：邮件发送失败时，返回验证码用于本地联调。
    MAIL_DEBUG_PRINT_CODE = os.getenv("MAIL_DEBUG_PRINT_CODE", "true").lower() == "true"
    MAIL_TIMEOUT_SECONDS = int(os.getenv("MAIL_TIMEOUT_SECONDS", "15"))

    # 多 SMTP 发件池（可与单 SMTP 并存）。
    MAIL_PROVIDERS_CONFIG = _load_mail_providers_from_env()
    # 全局优先顺序（逗号分隔），例如：qq,school,backup
    MAIL_PROVIDER_PRIORITY = os.getenv("MAIL_PROVIDER_PRIORITY", "").strip()
    # 用途路由配置（分号+逗号）：register:school,qq;reset_password:qq,backup;default:qq
    MAIL_PURPOSE_PROVIDER_MAP = os.getenv("MAIL_PURPOSE_PROVIDER_MAP", "").strip()

    # 验证码风控配置。
    AUTH_CODE_EXPIRE_MINUTES = int(os.getenv("AUTH_CODE_EXPIRE_MINUTES", "10"))
    AUTH_CODE_COOLDOWN_SECONDS = int(os.getenv("AUTH_CODE_COOLDOWN_SECONDS", "60"))
    AUTH_CODE_DAILY_LIMIT_PER_EMAIL = int(os.getenv("AUTH_CODE_DAILY_LIMIT_PER_EMAIL", "20"))
    AUTH_CODE_HOURLY_LIMIT_PER_IP = int(os.getenv("AUTH_CODE_HOURLY_LIMIT_PER_IP", "30"))


class DevelopmentConfig(BaseConfig):
    """开发环境配置。"""

    DEBUG = True


class ProductionConfig(BaseConfig):
    """生产环境配置。"""

    DEBUG = False


def get_config_class() -> type[BaseConfig]:
    """根据 FLASK_ENV 选择配置类。"""
    env = os.getenv("FLASK_ENV", "development").lower()
    if env == "production":
        return ProductionConfig
    return DevelopmentConfig
