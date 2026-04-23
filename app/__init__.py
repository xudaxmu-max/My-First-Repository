"""Flask 应用工厂。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, g, jsonify, session
from dotenv import load_dotenv

from app.blueprints.admin import admin_bp
from app.blueprints.public import public_bp
from app.config import INSTANCE_DIR, PROJECT_ROOT, get_config_class
from app.extensions import db, migrate
from app.models import AdminUser, UserAccount
from app.security import generate_csrf_token


def _safe_int(value: Any) -> int | None:
    """将 session 中的值安全转换为整数主键。"""
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def create_app() -> Flask:
    """创建并配置 Flask 应用实例。"""
    # 自动加载项目根目录下的 .env 文件，便于本地开发快速配置。
    load_dotenv(PROJECT_ROOT / ".env")

    app = Flask(
        __name__,
        instance_path=str(INSTANCE_DIR),
        instance_relative_config=False,
    )
    app.config.from_object(get_config_class())

    # 确保运行时目录存在，避免首次启动报错。
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(PROJECT_ROOT / "uploads").mkdir(parents=True, exist_ok=True)
    Path(app.config["IMAGE_UPLOAD_ROOT"]).mkdir(parents=True, exist_ok=True)

    # 初始化扩展。
    db.init_app(app)
    migrate.init_app(app, db)

    # 注册蓝图（前台 + 后台）。
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        """向模板注入全局函数。"""
        return {
            "csrf_token": generate_csrf_token,
        }

    @app.before_request
    def load_current_admin():
        """将当前登录管理员与前台用户加载到 g 变量。"""
        admin_id = _safe_int(session.get("admin_user_id"))
        g.current_admin = None
        if admin_id is not None:
            g.current_admin = db.session.get(AdminUser, admin_id)

        user_id = _safe_int(session.get("front_user_id"))
        g.current_user = None
        if user_id is not None:
            g.current_user = db.session.get(UserAccount, user_id)

    @app.get("/healthz")
    def healthz():
        """健康检查接口，供反向代理与容器编排探活使用。"""
        return jsonify({"status": "ok"})

    @app.errorhandler(413)
    def file_too_large(_error):
        """上传文件过大时给出友好提示。"""
        return "上传文件超过大小限制（20MB）。", 413

    return app
