"""安全相关工具函数。"""

from __future__ import annotations

import secrets

from flask import session


def generate_csrf_token() -> str:
    """生成并返回 CSRF Token。

    设计说明：
    - 若当前会话不存在 token，则生成并写入 session。
    - 模板中通过 {{ csrf_token() }} 使用。
    """
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["_csrf_token"] = token
    return token


def validate_csrf_token(form_token: str | None) -> bool:
    """校验表单中的 CSRF Token 是否与会话一致。"""
    session_token = session.get("_csrf_token")
    return bool(form_token and session_token and form_token == session_token)
