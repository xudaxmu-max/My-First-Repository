"""前台页面与提交接口。"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import (
    AdminUser,
    Announcement,
    FaqItem,
    ImportantDate,
    Registration,
    ScheduleItem,
    Submission,
    SubmissionFile,
    Topic,
    TravelInfo,
    UserAccount,
)
from app.security import validate_csrf_token
from app.utils.file_utils import allowed_file, save_submission_file, validate_submission_file_signature
from app.utils.home_sections import ensure_home_sections
from app.utils.organizers import ensure_organizer_units
from app.utils.site_visuals import (
    get_campus_photo_urls,
    get_home_hero_visual,
    get_news_cover_urls,
    get_schedule_background_visual,
    get_travel_map_visual,
)
from app.utils.verification import issue_email_code, verify_and_consume_email_code

public_bp = Blueprint("public", __name__)


def _is_yes(value: str | None) -> bool:
    """将表单中的“是/否”文本转换为布尔值。"""
    return (value or "").strip() in {"是", "yes", "Yes", "true", "1"}


def _client_ip() -> str | None:
    """获取请求来源IP。"""
    return request.headers.get("X-Forwarded-For", request.remote_addr)


@public_bp.route("/")
def home():
    """首页：展示论坛概览、最新公告和日程预览。"""
    home_sections = ensure_home_sections()
    section_map = {item.section_key: item for item in home_sections}

    latest_announcements = (
        Announcement.query.filter_by(status="published")
        .order_by(Announcement.is_top.desc(), Announcement.publish_at.desc(), Announcement.created_at.desc())
        .limit(5)
        .all()
    )
    preview_schedule = (
        ScheduleItem.query.filter_by(is_visible=True)
        .order_by(ScheduleItem.day_index.asc(), ScheduleItem.sort_order.asc(), ScheduleItem.id.asc())
        .limit(8)
        .all()
    )
    important_dates_preview = (
        ImportantDate.query.filter_by(is_visible=True)
        .order_by(ImportantDate.important_date.asc(), ImportantDate.sort_order.asc(), ImportantDate.id.asc())
        .limit(5)
        .all()
    )
    topics_preview = (
        Topic.query.filter_by(is_visible=True)
        .order_by(Topic.sort_order.asc(), Topic.id.asc())
        .limit(4)
        .all()
    )
    travel_preview = (
        TravelInfo.query.filter_by(is_visible=True)
        .order_by(TravelInfo.sort_order.asc(), TravelInfo.id.asc())
        .limit(3)
        .all()
    )
    faq_preview = (
        FaqItem.query.filter_by(is_visible=True)
        .order_by(FaqItem.sort_order.asc(), FaqItem.id.asc())
        .limit(3)
        .all()
    )
    organizer_units = [item for item in ensure_organizer_units() if item.is_visible]
    hero_visual = get_home_hero_visual()
    news_cover_urls = get_news_cover_urls(max_count=8)

    return render_template(
        "public/home.html",
        home_sections=home_sections,
        section_map=section_map,
        latest_announcements=latest_announcements,
        preview_schedule=preview_schedule,
        important_dates_preview=important_dates_preview,
        topics_preview=topics_preview,
        travel_preview=travel_preview,
        faq_preview=faq_preview,
        organizer_units=organizer_units,
        hero_visual=hero_visual,
        news_cover_urls=news_cover_urls,
    )


@public_bp.route("/about")
def about():
    """论坛介绍页面。"""
    campus_photos = get_campus_photo_urls(max_count=10)
    return render_template("public/about.html", campus_photos=campus_photos)


@public_bp.route("/organizers")
def organizers():
    """组织机构页面。"""
    items = [item for item in ensure_organizer_units() if item.is_visible]
    return render_template("public/organizers.html", items=items)


@public_bp.route("/announcements")
def announcements():
    """公告列表页（仅展示已发布公告）。"""
    items = (
        Announcement.query.filter_by(status="published")
        .order_by(Announcement.is_top.desc(), Announcement.publish_at.desc(), Announcement.created_at.desc())
        .all()
    )
    news_cover_urls = get_news_cover_urls(max_count=20)
    cover_map: dict[int, str] = {}
    for idx, item in enumerate(items):
        if idx < len(news_cover_urls):
            cover_map[item.id] = news_cover_urls[idx]
    return render_template("public/announcements.html", announcements=items, announcement_cover_map=cover_map)


@public_bp.route("/announcements/<int:announcement_id>")
def announcement_detail(announcement_id: int):
    """公告详情页。"""
    item = Announcement.query.filter_by(id=announcement_id, status="published").first_or_404()
    return render_template("public/announcement_detail.html", announcement=item)


@public_bp.route("/schedule")
def schedule():
    """日程页面。

    输出结构：
    - grouped_by_period: {period_label: {day_index: [ScheduleItem, ...]}}
    - day_numbers: 当前已有日程的天数列表
    """
    items = (
        ScheduleItem.query.filter_by(is_visible=True)
        .order_by(ScheduleItem.sort_order.asc(), ScheduleItem.day_index.asc(), ScheduleItem.id.asc())
        .all()
    )

    grouped_by_period: dict[str, dict[int, list[ScheduleItem]]] = defaultdict(lambda: defaultdict(list))
    day_numbers_set = set()
    for item in items:
        grouped_by_period[item.period_label][item.day_index].append(item)
        day_numbers_set.add(item.day_index)

    day_numbers = sorted(day_numbers_set)
    schedule_bg_visual = get_schedule_background_visual()
    return render_template(
        "public/schedule.html",
        grouped_by_period=grouped_by_period,
        day_numbers=day_numbers,
        schedule_bg_visual=schedule_bg_visual,
    )


@public_bp.route("/important-dates")
def important_dates():
    """重要日期页面。"""
    items = (
        ImportantDate.query.filter_by(is_visible=True)
        .order_by(ImportantDate.important_date.asc(), ImportantDate.sort_order.asc(), ImportantDate.id.asc())
        .all()
    )
    return render_template("public/important_dates.html", items=items)


@public_bp.route("/topics")
def topics():
    """议题专题页面。"""
    items = Topic.query.filter_by(is_visible=True).order_by(Topic.sort_order.asc(), Topic.id.asc()).all()
    return render_template("public/topics.html", items=items)


@public_bp.route("/travel-stay")
def travel_stay():
    """交通与住宿页面。"""
    items = (
        TravelInfo.query.filter_by(is_visible=True)
        .order_by(TravelInfo.category.asc(), TravelInfo.sort_order.asc(), TravelInfo.id.asc())
        .all()
    )
    grouped: dict[str, list[TravelInfo]] = defaultdict(list)
    for item in items:
        grouped[item.category].append(item)
    travel_map_visual = get_travel_map_visual()
    return render_template("public/travel_stay.html", grouped=grouped, travel_map_visual=travel_map_visual)


@public_bp.route("/faq")
def faq():
    """常见问题页面。"""
    items = FaqItem.query.filter_by(is_visible=True).order_by(FaqItem.category.asc(), FaqItem.sort_order.asc(), FaqItem.id.asc()).all()
    grouped: dict[str, list[FaqItem]] = defaultdict(list)
    for item in items:
        grouped[item.category or "其他"].append(item)
    return render_template("public/faq.html", grouped=grouped)


@public_bp.route("/auth")
def auth_page():
    """统一登录/注册入口页面。

    设计说明：
    - 参考用户指定站点的交互方式，使用“登录/注册”页签结构。
    - 后台管理员入口不再出现在主导航，而是在登录页中选择身份进入。
    """
    tab = (request.args.get("tab") or "login").strip().lower()
    if tab not in {"login", "register", "reset"}:
        tab = "login"
    role = (request.args.get("role") or "user").strip().lower()
    if role not in {"user", "admin"}:
        role = "user"
    next_url = (request.args.get("next") or "").strip()
    if next_url and not next_url.startswith("/"):
        next_url = ""
    return render_template("public/auth.html", active_tab=tab, active_role=role, next_url=next_url)


@public_bp.route("/auth/login", methods=["POST"])
def auth_login():
    """统一登录提交处理。

    支持两类身份：
    - 参会用户（user_accounts）
    - 后台管理员（admin_users）
    """
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("表单校验失败，请刷新后重试。", "danger")
        return redirect(url_for("public.auth_page", tab="login"))

    role = (request.form.get("role") or "user").strip().lower()
    account = (request.form.get("account") or "").strip()
    password = (request.form.get("password") or "").strip()
    next_url = (request.form.get("next") or "").strip()
    if next_url and not next_url.startswith("/"):
        next_url = ""

    if role not in {"user", "admin"}:
        role = "user"
    if not account or not password:
        flash("请输入账号和密码。", "danger")
        return redirect(url_for("public.auth_page", tab="login", role=role))

    if role == "admin":
        admin = AdminUser.query.filter_by(username=account, is_active=True).first()
        if not admin or not check_password_hash(admin.password_hash, password):
            flash("管理员账号或密码错误。", "danger")
            return redirect(url_for("public.auth_page", tab="login", role="admin"))

        # 清理前台用户会话，避免身份混淆。
        session.pop("front_user_id", None)
        session.pop("front_user_name", None)

        session["admin_user_id"] = admin.id
        session["admin_username"] = admin.username
        admin.last_login_at = datetime.now()
        db.session.commit()
        flash("管理员登录成功。", "success")
        return redirect(next_url or url_for("admin.dashboard"))

    user = UserAccount.query.filter_by(email=account, is_active=True).first()
    if not user or not check_password_hash(user.password_hash, password):
        flash("用户账号或密码错误。", "danger")
        return redirect(url_for("public.auth_page", tab="login", role="user"))

    # 清理管理员会话，避免身份混淆。
    session.pop("admin_user_id", None)
    session.pop("admin_username", None)

    session["front_user_id"] = user.id
    session["front_user_name"] = user.full_name
    flash("登录成功，欢迎回来。", "success")
    return redirect(url_for("public.home"))


@public_bp.route("/auth/send-code", methods=["POST"])
def auth_send_code():
    """发送邮箱验证码接口（注册/重置密码）。"""
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not validate_csrf_token(token):
        return jsonify({"success": False, "message": "表单校验失败，请刷新后重试。"}), 400

    purpose = (request.form.get("purpose") or "").strip().lower()
    email = (request.form.get("email") or "").strip().lower()
    if purpose not in {"register", "reset_password"}:
        return jsonify({"success": False, "message": "验证码用途无效。"}), 400
    if not email:
        return jsonify({"success": False, "message": "请输入邮箱。"}), 400

    # 注册：邮箱不能已存在；重置：邮箱必须存在。
    exists = UserAccount.query.filter_by(email=email).first()
    if purpose == "register" and exists:
        return jsonify({"success": False, "message": "该邮箱已注册，请直接登录。"}), 400
    if purpose == "reset_password" and not exists:
        return jsonify({"success": False, "message": "该邮箱尚未注册，请先注册账号。"}), 400

    result = issue_email_code(email=email, purpose=purpose, send_ip=_client_ip())
    status_code = 200 if result.get("success") else 429
    return jsonify(result), status_code


@public_bp.route("/auth/register", methods=["POST"])
def auth_register():
    """前台用户注册。"""
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("表单校验失败，请刷新后重试。", "danger")
        return redirect(url_for("public.auth_page", tab="register"))

    full_name = (request.form.get("full_name") or "").strip()
    gender = (request.form.get("gender") or "").strip() or None
    organization = (request.form.get("organization") or "").strip() or None
    phone = (request.form.get("phone") or "").strip() or None
    email = (request.form.get("email") or "").strip().lower()
    verification_code = (request.form.get("verification_code") or "").strip()
    password = (request.form.get("password") or "").strip()
    password_confirm = (request.form.get("password_confirm") or "").strip()

    if not full_name or not email or not password:
        flash("请完整填写注册必填信息。", "danger")
        return redirect(url_for("public.auth_page", tab="register"))

    if password != password_confirm:
        flash("两次输入的密码不一致。", "danger")
        return redirect(url_for("public.auth_page", tab="register"))

    if len(password) < 8:
        flash("密码长度至少为 8 位。", "danger")
        return redirect(url_for("public.auth_page", tab="register"))
    if not verification_code:
        flash("请输入邮箱验证码。", "danger")
        return redirect(url_for("public.auth_page", tab="register"))

    exists = UserAccount.query.filter_by(email=email).first()
    if exists:
        flash("该邮箱已注册，请直接登录。", "warning")
        return redirect(url_for("public.auth_page", tab="login", role="user"))

    ok, message = verify_and_consume_email_code(email=email, purpose="register", code=verification_code)
    if not ok:
        flash(message, "danger")
        return redirect(url_for("public.auth_page", tab="register"))

    user = UserAccount(
        full_name=full_name,
        gender=gender,
        organization=organization,
        phone=phone,
        email=email,
        password_hash=generate_password_hash(password),
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()

    flash("注册成功，请使用账号登录。", "success")
    return redirect(url_for("public.auth_page", tab="login", role="user"))


@public_bp.route("/auth/reset-password", methods=["POST"])
def auth_reset_password():
    """通过邮箱验证码重置密码。"""
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("表单校验失败，请刷新后重试。", "danger")
        return redirect(url_for("public.auth_page", tab="reset"))

    email = (request.form.get("email") or "").strip().lower()
    verification_code = (request.form.get("verification_code") or "").strip()
    new_password = (request.form.get("new_password") or "").strip()
    new_password_confirm = (request.form.get("new_password_confirm") or "").strip()

    if not email or not verification_code or not new_password:
        flash("请完整填写找回密码所需信息。", "danger")
        return redirect(url_for("public.auth_page", tab="reset"))
    if new_password != new_password_confirm:
        flash("两次输入的新密码不一致。", "danger")
        return redirect(url_for("public.auth_page", tab="reset"))
    if len(new_password) < 8:
        flash("新密码长度至少为 8 位。", "danger")
        return redirect(url_for("public.auth_page", tab="reset"))

    user = UserAccount.query.filter_by(email=email, is_active=True).first()
    if not user:
        flash("该邮箱账号不存在。", "danger")
        return redirect(url_for("public.auth_page", tab="reset"))

    ok, message = verify_and_consume_email_code(email=email, purpose="reset_password", code=verification_code)
    if not ok:
        flash(message, "danger")
        return redirect(url_for("public.auth_page", tab="reset"))

    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    flash("密码重置成功，请使用新密码登录。", "success")
    return redirect(url_for("public.auth_page", tab="login", role="user"))


@public_bp.route("/logout", methods=["POST"])
def logout():
    """前台用户退出登录。"""
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("表单校验失败，请刷新后重试。", "danger")
        return redirect(url_for("public.home"))

    session.pop("front_user_id", None)
    session.pop("front_user_name", None)
    flash("您已退出登录。", "info")
    return redirect(url_for("public.home"))


@public_bp.route("/register", methods=["GET", "POST"])
def register():
    """在线报名页面。

    POST 行为：
    - 校验必填字段
    - 写入报名表
    - 跳转到统一成功页
    """
    if request.method == "POST":
        if not validate_csrf_token(request.form.get("csrf_token")):
            flash("表单校验失败，请刷新后重试。", "danger")
            return redirect(url_for("public.register"))

        name = (request.form.get("name") or "").strip()
        gender = (request.form.get("gender") or "").strip()
        organization = (request.form.get("organization") or "").strip()
        identity = (request.form.get("identity") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()
        is_speaker = _is_yes(request.form.get("is_speaker"))
        is_submitter = _is_yes(request.form.get("is_submitter"))
        remark = (request.form.get("remark") or "").strip()

        required_fields = [name, gender, organization, identity, phone, email]
        if not all(required_fields):
            flash("请完整填写报名必填信息。", "danger")
            return redirect(url_for("public.register"))

        record = Registration(
            name=name,
            gender=gender,
            organization=organization,
            identity=identity,
            phone=phone,
            email=email,
            is_speaker=is_speaker,
            is_submitter=is_submitter,
            remark=remark,
        )
        db.session.add(record)
        db.session.commit()

        return redirect(
            url_for(
                "public.success",
                title="报名提交成功",
                desc=f"感谢报名，系统已记录您的信息（编号：R{record.id:04d}）。",
            )
        )

    return render_template("public/register.html")


@public_bp.route("/submit", methods=["GET", "POST"])
def submit():
    """投稿上传页面。

    POST 行为：
    - 校验文本字段
    - 校验附件合法性
    - 保存附件到磁盘
    - 写入投稿主表与附件表
    """
    if request.method == "POST":
        if not validate_csrf_token(request.form.get("csrf_token")):
            flash("表单校验失败，请刷新后重试。", "danger")
            return redirect(url_for("public.submit"))

        author_name = (request.form.get("author_name") or "").strip()
        organization = (request.form.get("organization") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()
        title = (request.form.get("title") or "").strip()
        research_direction = (request.form.get("research_direction") or "").strip()
        abstract = (request.form.get("abstract") or "").strip()
        topic_track = (request.form.get("topic_track") or "").strip()

        required_fields = [author_name, organization, phone, email, title, research_direction, abstract]
        if not all(required_fields):
            flash("请完整填写投稿必填信息。", "danger")
            return redirect(url_for("public.submit"))

        uploaded_file = request.files.get("attachment")
        if not uploaded_file or not uploaded_file.filename:
            flash("请上传投稿附件。", "danger")
            return redirect(url_for("public.submit"))

        allowed_extensions = set(current_app.config["ALLOWED_EXTENSIONS"])
        if not allowed_file(uploaded_file.filename, allowed_extensions):
            flash("附件格式不支持，请上传 pdf/doc/docx/ppt/pptx/zip 文件。", "danger")
            return redirect(url_for("public.submit"))

        signature_ok, signature_msg = validate_submission_file_signature(uploaded_file, uploaded_file.filename)
        if not signature_ok:
            flash(f"附件安全校验未通过：{signature_msg}", "danger")
            return redirect(url_for("public.submit"))

        # 优先尝试关联已报名记录（按邮箱倒序匹配最近一条）。
        related_registration = (
            Registration.query.filter_by(email=email)
            .order_by(Registration.created_at.desc())
            .first()
        )

        try:
            saved_file_info = save_submission_file(
                uploaded_file,
                current_app.config["UPLOAD_FOLDER"],
            )

            submission = Submission(
                registration_id=related_registration.id if related_registration else None,
                author_name=author_name,
                organization=organization,
                phone=phone,
                email=email,
                title=title,
                research_direction=research_direction,
                abstract=abstract,
                topic_track=topic_track or None,
            )
            db.session.add(submission)
            db.session.flush()  # 先拿到 submission.id 再写附件记录

            submission_file = SubmissionFile(
                submission_id=submission.id,
                original_name=saved_file_info["original_name"],
                stored_name=saved_file_info["stored_name"],
                stored_path=saved_file_info["stored_path"],
                file_ext=saved_file_info["file_ext"],
                file_size=saved_file_info["file_size"],
                sha256=saved_file_info["sha256"],
            )
            db.session.add(submission_file)
            db.session.commit()
        except Exception as exc:  # noqa: BLE001
            db.session.rollback()
            current_app.logger.exception("投稿提交失败: %s", exc)
            flash("投稿提交失败，请稍后重试或联系组委会。", "danger")
            return redirect(url_for("public.submit"))

        return redirect(
            url_for(
                "public.success",
                title="投稿提交成功",
                desc=f"感谢投稿，系统已记录稿件（编号：S{submission.id:04d}）。",
            )
        )

    return render_template("public/submit.html")


@public_bp.route("/contact")
def contact():
    """联系我们页面。"""
    return render_template("public/contact.html")


@public_bp.route("/success")
def success():
    """统一成功提示页。"""
    title = request.args.get("title", "提交成功")
    desc = request.args.get("desc", "感谢您的提交，组委会将尽快处理。")
    return render_template("public/success.html", title=title, desc=desc, now=datetime.now())
