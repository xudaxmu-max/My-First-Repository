"""邮箱验证码服务。"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import EmailVerificationCode
from app.utils.email_sender import send_email


def _purpose_label(purpose: str) -> str:
    if purpose == "register":
        return "注册"
    if purpose == "reset_password":
        return "重置密码"
    return "身份校验"


def _now() -> datetime:
    return datetime.now()


def issue_email_code(*, email: str, purpose: str, send_ip: str | None) -> dict:
    """签发邮箱验证码（含冷却/限流/过期控制）。"""
    now = _now()
    cooldown_seconds = int(current_app.config.get("AUTH_CODE_COOLDOWN_SECONDS", 60))
    expire_minutes = int(current_app.config.get("AUTH_CODE_EXPIRE_MINUTES", 10))
    daily_limit = int(current_app.config.get("AUTH_CODE_DAILY_LIMIT_PER_EMAIL", 20))
    hourly_ip_limit = int(current_app.config.get("AUTH_CODE_HOURLY_LIMIT_PER_IP", 30))

    latest = (
        EmailVerificationCode.query.filter_by(email=email, purpose=purpose)
        .order_by(EmailVerificationCode.created_at.desc())
        .first()
    )
    if latest:
        diff = (now - latest.created_at).total_seconds()
        if diff < cooldown_seconds:
            remain = int(cooldown_seconds - diff)
            return {
                "success": False,
                "message": f"请求过于频繁，请 {remain} 秒后再试。",
                "cooldown_seconds": remain,
            }

    day_start = datetime(now.year, now.month, now.day)
    email_daily_count = (
        EmailVerificationCode.query.filter(
            EmailVerificationCode.email == email,
            EmailVerificationCode.purpose == purpose,
            EmailVerificationCode.created_at >= day_start,
        ).count()
    )
    if email_daily_count >= daily_limit:
        return {
            "success": False,
            "message": "该邮箱今日验证码发送次数已达上限，请明天再试。",
            "cooldown_seconds": cooldown_seconds,
        }

    if send_ip:
        ip_window_start = now - timedelta(hours=1)
        ip_hourly_count = (
            EmailVerificationCode.query.filter(
                EmailVerificationCode.send_ip == send_ip,
                EmailVerificationCode.created_at >= ip_window_start,
            ).count()
        )
        if ip_hourly_count >= hourly_ip_limit:
            return {
                "success": False,
                "message": "该IP请求过于频繁，请稍后再试。",
                "cooldown_seconds": cooldown_seconds,
            }

    code = "".join(random.choices("0123456789", k=6))
    expires_at = now + timedelta(minutes=expire_minutes)

    record = EmailVerificationCode(
        email=email,
        purpose=purpose,
        code_hash=generate_password_hash(code),
        send_ip=send_ip,
        expires_at=expires_at,
        is_used=False,
    )
    db.session.add(record)
    db.session.commit()

    purpose_text = _purpose_label(purpose)
    subject = f"【海洋论坛】{purpose_text}验证码"
    body = (
        f"您好，\n\n"
        f"您本次用于{purpose_text}的验证码为：{code}\n"
        f"有效期：{expire_minutes} 分钟。\n"
        f"若非本人操作，请忽略本邮件。\n\n"
        f"首届海洋领域全国重点实验室研究生学术论坛组委会"
    )
    send_ok, send_msg = send_email(to_email=email, subject=subject, body=body, purpose=purpose)

    debug_mode = bool(current_app.config.get("MAIL_DEBUG_PRINT_CODE", False))
    is_dev = bool(current_app.debug)

    if not send_ok and not debug_mode:
        return {
            "success": False,
            "message": f"验证码发送失败：{send_msg}",
            "cooldown_seconds": cooldown_seconds,
        }

    message = "验证码已发送，请注意查收邮箱。"
    if not send_ok and debug_mode:
        message = "邮件服务未配置，已启用开发模式验证码。"

    result = {
        "success": True,
        "message": message,
        "cooldown_seconds": cooldown_seconds,
    }
    # 仅在开发模式返回明文验证码，方便本地测试。
    if (not send_ok and debug_mode) or (is_dev and debug_mode):
        result["debug_code"] = code
    return result


def verify_and_consume_email_code(*, email: str, purpose: str, code: str) -> tuple[bool, str]:
    """校验并消费验证码。"""
    now = _now()
    record = (
        EmailVerificationCode.query.filter_by(
            email=email,
            purpose=purpose,
            is_used=False,
        )
        .order_by(EmailVerificationCode.created_at.desc())
        .first()
    )
    if not record:
        return False, "验证码不存在或已失效。"

    if record.expires_at < now:
        return False, "验证码已过期，请重新获取。"

    if not check_password_hash(record.code_hash, code):
        return False, "验证码错误，请检查后重试。"

    record.is_used = True
    record.used_at = now
    db.session.commit()
    return True, "ok"
