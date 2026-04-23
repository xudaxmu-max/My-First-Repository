"""审计日志工具函数。"""

from __future__ import annotations

from flask import Request

from app.extensions import db
from app.models import AuditLog


def write_audit_log(
    *,
    admin_id: int | None,
    action: str,
    target_table: str | None = None,
    target_id: str | None = None,
    detail: str | None = None,
    request_obj: Request | None = None,
) -> None:
    """写入一条后台审计日志。"""
    ip = None
    if request_obj is not None:
        ip = request_obj.headers.get("X-Forwarded-For", request_obj.remote_addr)

    log = AuditLog(
        admin_id=admin_id,
        action=action,
        target_table=target_table,
        target_id=target_id,
        detail=detail,
        ip=ip,
    )
    db.session.add(log)
    db.session.commit()
