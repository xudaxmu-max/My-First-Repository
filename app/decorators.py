"""自定义装饰器。"""

from __future__ import annotations

from functools import wraps

from flask import flash, redirect, request, session, url_for


def admin_login_required(view_func):
    """后台登录保护装饰器。

    规则：
    - 未登录用户访问后台受保护页面时，跳转到登录页。
    - 登录后可通过 next 参数返回原始页面。
    """

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("admin_user_id"):
            flash("请先登录后台管理系统。", "warning")
            return redirect(url_for("public.auth_page", tab="login", role="admin", next=request.path))
        return view_func(*args, **kwargs)

    return wrapper
