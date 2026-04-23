"""邮件发送工具。"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

from flask import current_app


def _to_bool(value: Any) -> bool:
    """将配置值转换为布尔类型。"""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(raw: str | None) -> list[str]:
    """解析逗号分隔字符串。"""
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_purpose_map(raw: str | None) -> dict[str, list[str]]:
    """解析用途路由配置。

    示例：
    register:school,qq;reset_password:qq,backup;default:qq
    """
    result: dict[str, list[str]] = {}
    if not raw:
        return result
    groups = [group.strip() for group in raw.split(";") if group.strip()]
    for group in groups:
        if ":" not in group:
            continue
        key, value = group.split(":", 1)
        key = key.strip()
        if not key:
            continue
        result[key] = _parse_csv(value)
    return result


def _load_provider_pool() -> dict[str, dict[str, Any]]:
    """加载可用发件通道池。"""
    pool: dict[str, dict[str, Any]] = {}

    # 1) 先加载多 SMTP 池配置。
    multi = current_app.config.get("MAIL_PROVIDERS_CONFIG") or {}
    for name, provider in multi.items():
        if not isinstance(provider, dict):
            continue
        host = str(provider.get("host", "")).strip()
        from_email = str(provider.get("from", "")).strip()
        if not host or not from_email:
            continue
        pool[name] = {
            "host": host,
            "port": int(provider.get("port", 465)),
            "username": str(provider.get("username", "")).strip(),
            "password": str(provider.get("password", "")).strip(),
            "from": from_email,
            "use_tls": _to_bool(provider.get("use_tls", False)),
        }

    # 2) 兼容旧单 SMTP 配置（作为 fallback 通道）。
    legacy_host = str(current_app.config.get("MAIL_HOST", "")).strip()
    legacy_from = str(current_app.config.get("MAIL_FROM", "")).strip() or str(
        current_app.config.get("MAIL_USERNAME", "")
    ).strip()
    if legacy_host and legacy_from:
        pool.setdefault(
            "legacy",
            {
                "host": legacy_host,
                "port": int(current_app.config.get("MAIL_PORT", 465)),
                "username": str(current_app.config.get("MAIL_USERNAME", "")).strip(),
                "password": str(current_app.config.get("MAIL_PASSWORD", "")).strip(),
                "from": legacy_from,
                "use_tls": _to_bool(current_app.config.get("MAIL_USE_TLS", False)),
            },
        )

    return pool


def _resolve_provider_order(*, purpose: str | None, pool: dict[str, dict[str, Any]]) -> list[str]:
    """解析发件通道优先级顺序。"""
    available = list(pool.keys())
    if not available:
        return []

    raw_map = current_app.config.get("MAIL_PURPOSE_PROVIDER_MAP", "")
    purpose_map = _parse_purpose_map(raw_map)
    global_priority = _parse_csv(current_app.config.get("MAIL_PROVIDER_PRIORITY", ""))

    ordered: list[str] = []
    if purpose and purpose in purpose_map:
        ordered.extend(purpose_map[purpose])
    elif "default" in purpose_map:
        ordered.extend(purpose_map["default"])
    ordered.extend(global_priority)
    ordered.extend(available)

    # 去重并过滤不存在通道。
    seen = set()
    final_order: list[str] = []
    for name in ordered:
        if name in seen:
            continue
        if name not in pool:
            continue
        seen.add(name)
        final_order.append(name)

    return final_order


def _send_with_provider(
    *,
    provider_name: str,
    provider: dict[str, Any],
    to_email: str,
    subject: str,
    body: str,
) -> tuple[bool, str]:
    """使用单个 SMTP 通道发送邮件。"""
    host = provider["host"]
    port = int(provider.get("port", 465))
    username = provider.get("username", "")
    password = provider.get("password", "")
    from_email = provider["from"]
    use_tls = _to_bool(provider.get("use_tls", False))
    timeout_seconds = int(current_app.config.get("MAIL_TIMEOUT_SECONDS", 15))

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(body)

    try:
        if use_tls:
            with smtplib.SMTP(host, port, timeout=timeout_seconds) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                if username and password:
                    server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP_SSL(host, port, timeout=timeout_seconds) as server:
                if username and password:
                    server.login(username, password)
                server.send_message(msg)
    except Exception as exc:  # noqa: BLE001
        return False, f"{provider_name} 发送失败：{exc}"

    return True, f"ok:{provider_name}"


def send_email(*, to_email: str, subject: str, body: str, purpose: str | None = None) -> tuple[bool, str]:
    """通过 SMTP 发送邮件（支持多通道自动故障切换）。

    返回：
    - (True, "ok")：发送成功
    - (False, "错误信息")：发送失败
    """
    pool = _load_provider_pool()
    if not pool:
        return False, "邮件服务未配置可用发件通道。"

    order = _resolve_provider_order(purpose=purpose, pool=pool)
    if not order:
        return False, "邮件服务路由无可用发件通道。"

    errors: list[str] = []
    for provider_name in order:
        ok, msg = _send_with_provider(
            provider_name=provider_name,
            provider=pool[provider_name],
            to_email=to_email,
            subject=subject,
            body=body,
        )
        if ok:
            return True, msg
        errors.append(msg)

    return False, "；".join(errors) if errors else "未知邮件发送错误。"
