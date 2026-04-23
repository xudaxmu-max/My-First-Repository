"""后台管理路由。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from app.decorators import admin_login_required
from app.extensions import db
from app.models import (
    Announcement,
    FaqItem,
    HomeSection,
    ImportantDate,
    OrganizerUnit,
    Registration,
    ScheduleItem,
    Submission,
    SubmissionFile,
    Topic,
    TravelInfo,
)
from app.security import validate_csrf_token
from app.utils.audit import write_audit_log
from app.utils.excel_export import build_registrations_excel, build_submissions_excel
from app.utils.home_sections import ensure_home_sections
from app.utils.organizers import ensure_organizer_units
from app.utils.html_sanitize import sanitize_announcement_html
from app.utils.image_pipeline import allowed_image_file, delete_generated_asset_by_webp_url, process_uploaded_image
from app.utils.site_visuals import HOME_HERO_THUMB_REL, HOME_HERO_WEBP_REL, get_home_hero_visual

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _check_csrf_or_redirect(redirect_endpoint: str):
    """统一校验 CSRF，失败则重定向。

    返回值：
    - 校验成功：None
    - 校验失败：重定向响应对象
    """
    if validate_csrf_token(request.form.get("csrf_token")):
        return None
    flash("表单校验失败，请刷新页面后重试。", "danger")
    return redirect(url_for(redirect_endpoint))


def _parse_optional_date(value: str | None):
    """解析可选日期字段（YYYY-MM-DD）。"""
    text = (value or "").strip()
    if not text:
        return None
    return datetime.strptime(text, "%Y-%m-%d").date()


def _parse_optional_time(value: str | None):
    """解析可选时间字段（HH:MM）。"""
    text = (value or "").strip()
    if not text:
        return None
    return datetime.strptime(text, "%H:%M").time()


def _save_image_from_request(
    *,
    field_name: str,
    module: str,
    output_size: tuple[int, int] | None = None,
    thumb_size: tuple[int, int] | None = None,
    fixed_basename: str | None = None,
) -> dict[str, str] | None:
    """从当前请求中读取并处理图片上传。

    返回：
    - None：本次未上传新图片
    - dict：包含 webp_url、thumb_url、original_url 等信息
    """
    file_storage = request.files.get(field_name)
    if not file_storage:
        return None

    filename = (file_storage.filename or "").strip()
    if not filename:
        return None

    allowed_extensions = set(current_app.config["IMAGE_ALLOWED_EXTENSIONS"])
    if not allowed_image_file(filename, allowed_extensions):
        allowed_text = " / ".join(sorted(allowed_extensions))
        raise ValueError(f"图片格式不支持，请上传：{allowed_text}")

    return process_uploaded_image(
        file_storage=file_storage,
        module=module,
        output_size=output_size or tuple(current_app.config["IMAGE_MAIN_SIZE"]),
        thumb_size=thumb_size or tuple(current_app.config["IMAGE_THUMB_SIZE"]),
        fixed_basename=fixed_basename,
    )


def _clear_home_hero_assets() -> None:
    """清空首页主视觉素材。"""
    static_root = Path(current_app.root_path) / "static"
    (static_root / HOME_HERO_WEBP_REL).unlink(missing_ok=True)
    (static_root / HOME_HERO_THUMB_REL).unlink(missing_ok=True)

    original_dir = static_root / "uploads" / "media" / "hero" / "original"
    if original_dir.exists():
        for old_file in original_dir.glob("home-hero.*"):
            if old_file.is_file():
                old_file.unlink(missing_ok=True)


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """兼容旧后台登录地址，统一跳转到前台认证中心。"""
    return redirect(url_for("public.auth_page", tab="login", role="admin", next=request.args.get("next")))


@admin_bp.route("/logout", methods=["POST"])
@admin_login_required
def logout():
    """后台退出登录。"""
    csrf_failed = _check_csrf_or_redirect("admin.dashboard")
    if csrf_failed:
        return csrf_failed

    session.pop("admin_user_id", None)
    session.pop("admin_username", None)
    flash("您已退出后台登录。", "info")
    return redirect(url_for("admin.login"))


@admin_bp.route("")
@admin_bp.route("/")
@admin_login_required
def dashboard():
    """后台首页。"""
    organizer_items = ensure_organizer_units()

    registration_count = Registration.query.count()
    submission_count = Submission.query.count()
    announcement_count = Announcement.query.count()
    schedule_count = ScheduleItem.query.count()
    important_date_count = ImportantDate.query.count()
    topic_count = Topic.query.count()
    faq_count = FaqItem.query.count()
    travel_info_count = TravelInfo.query.count()
    organizer_count = len(organizer_items)
    home_section_count = HomeSection.query.count()

    latest_registrations = Registration.query.order_by(Registration.created_at.desc()).limit(5).all()
    latest_submissions = Submission.query.order_by(Submission.created_at.desc()).limit(5).all()

    return render_template(
        "admin/dashboard.html",
        registration_count=registration_count,
        submission_count=submission_count,
        announcement_count=announcement_count,
        schedule_count=schedule_count,
        important_date_count=important_date_count,
        topic_count=topic_count,
        faq_count=faq_count,
        travel_info_count=travel_info_count,
        organizer_count=organizer_count,
        home_section_count=home_section_count,
        latest_registrations=latest_registrations,
        latest_submissions=latest_submissions,
    )


@admin_bp.route("/registrations")
@admin_login_required
def registrations():
    """报名管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = Registration.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                Registration.name.like(like),
                Registration.organization.like(like),
                Registration.email.like(like),
            )
        )

    items = query.order_by(Registration.created_at.desc()).all()
    return render_template("admin/registrations.html", items=items, keyword=keyword)


@admin_bp.route("/registrations/export")
@admin_login_required
def export_registrations():
    """导出报名信息为 Excel。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = Registration.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                Registration.name.like(like),
                Registration.organization.like(like),
                Registration.email.like(like),
            )
        )

    items = query.order_by(Registration.created_at.desc()).all()
    output = build_registrations_excel(items)
    filename = f"报名信息导出_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@admin_bp.route("/registrations/<int:registration_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_registration(registration_id: int):
    """编辑报名信息（满足“修改错误数据”需求）。"""
    item = Registration.query.get_or_404(registration_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.registrations")
        if csrf_failed:
            return csrf_failed

        item.name = (request.form.get("name") or "").strip()
        item.gender = (request.form.get("gender") or "").strip()
        item.organization = (request.form.get("organization") or "").strip()
        item.identity = (request.form.get("identity") or "").strip()
        item.phone = (request.form.get("phone") or "").strip()
        item.email = (request.form.get("email") or "").strip()
        item.is_speaker = (request.form.get("is_speaker") or "") == "是"
        item.is_submitter = (request.form.get("is_submitter") or "") == "是"
        item.remark = (request.form.get("remark") or "").strip()

        if not all([item.name, item.gender, item.organization, item.identity, item.phone, item.email]):
            flash("请完整填写必填信息。", "danger")
            return render_template("admin/registration_form.html", item=item)

        db.session.commit()
        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_registration",
            target_table="registrations",
            target_id=str(item.id),
            detail=f"更新报名信息：{item.name}",
            request_obj=request,
        )
        flash("报名信息已更新。", "success")
        return redirect(url_for("admin.registrations"))

    return render_template("admin/registration_form.html", item=item)


@admin_bp.route("/registrations/<int:registration_id>/delete", methods=["POST"])
@admin_login_required
def delete_registration(registration_id: int):
    """删除报名记录。"""
    csrf_failed = _check_csrf_or_redirect("admin.registrations")
    if csrf_failed:
        return csrf_failed

    item = Registration.query.get_or_404(registration_id)
    name = item.name
    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_registration",
        target_table="registrations",
        target_id=str(registration_id),
        detail=f"删除报名信息：{name}",
        request_obj=request,
    )
    flash("报名记录已删除。", "success")
    return redirect(url_for("admin.registrations"))


@admin_bp.route("/submissions")
@admin_login_required
def submissions():
    """投稿管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = Submission.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                Submission.author_name.like(like),
                Submission.title.like(like),
                Submission.organization.like(like),
            )
        )

    items = query.order_by(Submission.created_at.desc()).all()
    return render_template("admin/submissions.html", items=items, keyword=keyword)


@admin_bp.route("/submissions/export")
@admin_login_required
def export_submissions():
    """导出投稿信息为 Excel。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = Submission.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                Submission.author_name.like(like),
                Submission.title.like(like),
                Submission.organization.like(like),
            )
        )

    items = query.order_by(Submission.created_at.desc()).all()
    output = build_submissions_excel(items)
    filename = f"投稿信息导出_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@admin_bp.route("/submissions/<int:submission_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_submission(submission_id: int):
    """编辑投稿信息。"""
    item = Submission.query.get_or_404(submission_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.submissions")
        if csrf_failed:
            return csrf_failed

        item.author_name = (request.form.get("author_name") or "").strip()
        item.organization = (request.form.get("organization") or "").strip()
        item.phone = (request.form.get("phone") or "").strip()
        item.email = (request.form.get("email") or "").strip()
        item.title = (request.form.get("title") or "").strip()
        item.research_direction = (request.form.get("research_direction") or "").strip()
        item.abstract = (request.form.get("abstract") or "").strip()
        item.topic_track = (request.form.get("topic_track") or "").strip() or None

        if not all(
            [
                item.author_name,
                item.organization,
                item.phone,
                item.email,
                item.title,
                item.research_direction,
                item.abstract,
            ]
        ):
            flash("请完整填写必填信息。", "danger")
            return render_template("admin/submission_form.html", item=item)

        db.session.commit()
        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_submission",
            target_table="submissions",
            target_id=str(item.id),
            detail=f"更新投稿信息：{item.title}",
            request_obj=request,
        )
        flash("投稿信息已更新。", "success")
        return redirect(url_for("admin.submissions"))

    return render_template("admin/submission_form.html", item=item)


@admin_bp.route("/submissions/<int:submission_id>/delete", methods=["POST"])
@admin_login_required
def delete_submission(submission_id: int):
    """删除投稿记录，同时尝试删除磁盘附件。"""
    csrf_failed = _check_csrf_or_redirect("admin.submissions")
    if csrf_failed:
        return csrf_failed

    item = Submission.query.get_or_404(submission_id)
    title = item.title

    for f in item.files:
        file_path = Path(f.stored_path)
        if file_path.exists() and file_path.is_file():
            file_path.unlink(missing_ok=True)

    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_submission",
        target_table="submissions",
        target_id=str(submission_id),
        detail=f"删除投稿：{title}",
        request_obj=request,
    )
    flash("投稿记录已删除。", "success")
    return redirect(url_for("admin.submissions"))


@admin_bp.route("/files/<int:file_id>/download")
@admin_login_required
def download_submission_file(file_id: int):
    """下载投稿附件（仅后台可访问）。"""
    item = SubmissionFile.query.get_or_404(file_id)
    path = Path(item.stored_path)
    if not path.exists() or not path.is_file():
        abort(404, "附件不存在或已被移动。")

    return send_file(path, as_attachment=True, download_name=item.original_name)


@admin_bp.route("/schedules")
@admin_login_required
def schedules():
    """日程管理列表。"""
    day = (request.args.get("day") or "").strip()
    keyword = (request.args.get("keyword") or "").strip()

    query = ScheduleItem.query
    if day.isdigit():
        query = query.filter(ScheduleItem.day_index == int(day))
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                ScheduleItem.period_label.like(like),
                ScheduleItem.session_title.like(like),
                ScheduleItem.location.like(like),
            )
        )

    items = query.order_by(ScheduleItem.day_index.asc(), ScheduleItem.sort_order.asc(), ScheduleItem.id.asc()).all()
    return render_template("admin/schedules.html", items=items, day=day, keyword=keyword)


@admin_bp.route("/schedules/create", methods=["GET", "POST"])
@admin_login_required
def create_schedule():
    """新增日程条目。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.schedules")
        if csrf_failed:
            return csrf_failed

        try:
            day_index = int((request.form.get("day_index") or "").strip())
            sort_order = int((request.form.get("sort_order") or "100").strip())
            date_value = _parse_optional_date(request.form.get("date"))
            start_time = _parse_optional_time(request.form.get("start_time"))
            end_time = _parse_optional_time(request.form.get("end_time"))
        except ValueError:
            flash("日期、时间或排序格式错误，请按提示填写。", "danger")
            return render_template("admin/schedule_form.html", item=None)

        period_label = (request.form.get("period_label") or "").strip()
        session_title = (request.form.get("session_title") or "").strip()
        session_type = (request.form.get("session_type") or "").strip() or None
        location = (request.form.get("location") or "").strip() or None
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        if day_index <= 0 or not period_label or not session_title:
            flash("请完整填写必填项，并确保“会期天数”为正整数。", "danger")
            return render_template("admin/schedule_form.html", item=None)

        item = ScheduleItem(
            day_index=day_index,
            date=date_value,
            start_time=start_time,
            end_time=end_time,
            period_label=period_label,
            session_title=session_title,
            session_type=session_type,
            location=location,
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_schedule_item",
            target_table="schedule_items",
            target_id=str(item.id),
            detail=f"新增日程：Day{item.day_index} {item.period_label}",
            request_obj=request,
        )
        flash("日程条目已新增。", "success")
        return redirect(url_for("admin.schedules"))

    return render_template("admin/schedule_form.html", item=None)


@admin_bp.route("/schedules/<int:schedule_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_schedule(schedule_id: int):
    """编辑日程条目。"""
    item = ScheduleItem.query.get_or_404(schedule_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.schedules")
        if csrf_failed:
            return csrf_failed

        try:
            day_index = int((request.form.get("day_index") or "").strip())
            sort_order = int((request.form.get("sort_order") or "100").strip())
            date_value = _parse_optional_date(request.form.get("date"))
            start_time = _parse_optional_time(request.form.get("start_time"))
            end_time = _parse_optional_time(request.form.get("end_time"))
        except ValueError:
            flash("日期、时间或排序格式错误，请按提示填写。", "danger")
            return render_template("admin/schedule_form.html", item=item)

        period_label = (request.form.get("period_label") or "").strip()
        session_title = (request.form.get("session_title") or "").strip()
        session_type = (request.form.get("session_type") or "").strip() or None
        location = (request.form.get("location") or "").strip() or None
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        if day_index <= 0 or not period_label or not session_title:
            flash("请完整填写必填项，并确保“会期天数”为正整数。", "danger")
            return render_template("admin/schedule_form.html", item=item)

        item.day_index = day_index
        item.date = date_value
        item.start_time = start_time
        item.end_time = end_time
        item.period_label = period_label
        item.session_title = session_title
        item.session_type = session_type
        item.location = location
        item.sort_order = sort_order
        item.is_visible = is_visible

        db.session.commit()
        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_schedule_item",
            target_table="schedule_items",
            target_id=str(item.id),
            detail=f"更新日程：Day{item.day_index} {item.period_label}",
            request_obj=request,
        )
        flash("日程条目已更新。", "success")
        return redirect(url_for("admin.schedules"))

    return render_template("admin/schedule_form.html", item=item)


@admin_bp.route("/schedules/<int:schedule_id>/delete", methods=["POST"])
@admin_login_required
def delete_schedule(schedule_id: int):
    """删除日程条目。"""
    csrf_failed = _check_csrf_or_redirect("admin.schedules")
    if csrf_failed:
        return csrf_failed

    item = ScheduleItem.query.get_or_404(schedule_id)
    detail = f"删除日程：Day{item.day_index} {item.period_label}"
    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_schedule_item",
        target_table="schedule_items",
        target_id=str(schedule_id),
        detail=detail,
        request_obj=request,
    )
    flash("日程条目已删除。", "success")
    return redirect(url_for("admin.schedules"))


@admin_bp.route("/important-dates")
@admin_login_required
def important_dates():
    """重要日期管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = ImportantDate.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                ImportantDate.title.like(like),
                ImportantDate.phase.like(like),
                ImportantDate.description.like(like),
            )
        )
    items = query.order_by(ImportantDate.important_date.asc(), ImportantDate.sort_order.asc(), ImportantDate.id.asc()).all()
    return render_template("admin/important_dates.html", items=items, keyword=keyword)


@admin_bp.route("/important-dates/create", methods=["GET", "POST"])
@admin_login_required
def create_important_date():
    """新增重要日期。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.important_dates")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        phase = (request.form.get("phase") or "").strip() or None
        description = (request.form.get("description") or "").strip() or None
        is_highlight = (request.form.get("is_highlight") or "no") == "yes"
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            important_date_value = datetime.strptime((request.form.get("important_date") or "").strip(), "%Y-%m-%d").date()
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("日期或排序格式错误，请检查后重试。", "danger")
            return render_template("admin/important_date_form.html", item=None)

        if not title:
            flash("请填写事件标题。", "danger")
            return render_template("admin/important_date_form.html", item=None)

        item = ImportantDate(
            title=title,
            important_date=important_date_value,
            phase=phase,
            description=description,
            is_highlight=is_highlight,
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_important_date",
            target_table="important_dates",
            target_id=str(item.id),
            detail=f"新增重要日期：{item.title}",
            request_obj=request,
        )
        flash("重要日期已新增。", "success")
        return redirect(url_for("admin.important_dates"))

    return render_template("admin/important_date_form.html", item=None)


@admin_bp.route("/important-dates/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_important_date(item_id: int):
    """编辑重要日期。"""
    item = ImportantDate.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.important_dates")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        phase = (request.form.get("phase") or "").strip() or None
        description = (request.form.get("description") or "").strip() or None
        is_highlight = (request.form.get("is_highlight") or "no") == "yes"
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            important_date_value = datetime.strptime((request.form.get("important_date") or "").strip(), "%Y-%m-%d").date()
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("日期或排序格式错误，请检查后重试。", "danger")
            return render_template("admin/important_date_form.html", item=item)

        if not title:
            flash("请填写事件标题。", "danger")
            return render_template("admin/important_date_form.html", item=item)

        item.title = title
        item.important_date = important_date_value
        item.phase = phase
        item.description = description
        item.is_highlight = is_highlight
        item.sort_order = sort_order
        item.is_visible = is_visible
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_important_date",
            target_table="important_dates",
            target_id=str(item.id),
            detail=f"更新重要日期：{item.title}",
            request_obj=request,
        )
        flash("重要日期已更新。", "success")
        return redirect(url_for("admin.important_dates"))

    return render_template("admin/important_date_form.html", item=item)


@admin_bp.route("/important-dates/<int:item_id>/delete", methods=["POST"])
@admin_login_required
def delete_important_date(item_id: int):
    """删除重要日期。"""
    csrf_failed = _check_csrf_or_redirect("admin.important_dates")
    if csrf_failed:
        return csrf_failed

    item = ImportantDate.query.get_or_404(item_id)
    title = item.title
    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_important_date",
        target_table="important_dates",
        target_id=str(item_id),
        detail=f"删除重要日期：{title}",
        request_obj=request,
    )
    flash("重要日期已删除。", "success")
    return redirect(url_for("admin.important_dates"))


@admin_bp.route("/topics")
@admin_login_required
def topics():
    """议题专题管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = Topic.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(db.or_(Topic.title.like(like), Topic.subtitle.like(like), Topic.description.like(like)))
    items = query.order_by(Topic.sort_order.asc(), Topic.id.asc()).all()
    return render_template("admin/topics.html", items=items, keyword=keyword)


@admin_bp.route("/topics/create", methods=["GET", "POST"])
@admin_login_required
def create_topic():
    """新增议题专题。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.topics")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        subtitle = (request.form.get("subtitle") or "").strip() or None
        description = (request.form.get("description") or "").strip()
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/topic_form.html", item=None)

        try:
            uploaded_image = _save_image_from_request(field_name="cover_image_file", module="topics")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/topic_form.html", item=None)

        if not title or not description:
            flash("请填写议题名称与说明。", "danger")
            return render_template("admin/topic_form.html", item=None)

        item = Topic(
            title=title,
            subtitle=subtitle,
            description=description,
            cover_image_url=(uploaded_image["webp_url"] if uploaded_image else None),
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_topic",
            target_table="topics",
            target_id=str(item.id),
            detail=f"新增议题：{item.title}",
            request_obj=request,
        )
        flash("议题专题已新增。", "success")
        return redirect(url_for("admin.topics"))

    return render_template("admin/topic_form.html", item=None)


@admin_bp.route("/topics/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_topic(item_id: int):
    """编辑议题专题。"""
    item = Topic.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.topics")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        subtitle = (request.form.get("subtitle") or "").strip() or None
        description = (request.form.get("description") or "").strip()
        remove_cover_image = (request.form.get("remove_cover_image") or "") == "yes"
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/topic_form.html", item=item)

        try:
            uploaded_image = _save_image_from_request(field_name="cover_image_file", module="topics")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/topic_form.html", item=item)

        if not title or not description:
            flash("请填写议题名称与说明。", "danger")
            return render_template("admin/topic_form.html", item=item)

        old_cover_image_url = item.cover_image_url
        next_cover_image_url = item.cover_image_url
        if remove_cover_image:
            next_cover_image_url = None
        if uploaded_image:
            next_cover_image_url = uploaded_image["webp_url"]

        item.title = title
        item.subtitle = subtitle
        item.description = description
        item.cover_image_url = next_cover_image_url
        item.sort_order = sort_order
        item.is_visible = is_visible
        db.session.commit()

        # 替换或清空图片后，清理上一版自动生成素材。
        if old_cover_image_url and old_cover_image_url != next_cover_image_url:
            delete_generated_asset_by_webp_url(old_cover_image_url)

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_topic",
            target_table="topics",
            target_id=str(item.id),
            detail=f"更新议题：{item.title}",
            request_obj=request,
        )
        flash("议题专题已更新。", "success")
        return redirect(url_for("admin.topics"))

    return render_template("admin/topic_form.html", item=item)


@admin_bp.route("/topics/<int:item_id>/delete", methods=["POST"])
@admin_login_required
def delete_topic(item_id: int):
    """删除议题专题。"""
    csrf_failed = _check_csrf_or_redirect("admin.topics")
    if csrf_failed:
        return csrf_failed

    item = Topic.query.get_or_404(item_id)
    title = item.title
    old_cover_image_url = item.cover_image_url
    db.session.delete(item)
    db.session.commit()

    if old_cover_image_url:
        delete_generated_asset_by_webp_url(old_cover_image_url)

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_topic",
        target_table="topics",
        target_id=str(item_id),
        detail=f"删除议题：{title}",
        request_obj=request,
    )
    flash("议题专题已删除。", "success")
    return redirect(url_for("admin.topics"))


@admin_bp.route("/faqs")
@admin_login_required
def faqs():
    """FAQ 管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = FaqItem.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(db.or_(FaqItem.question.like(like), FaqItem.answer.like(like), FaqItem.category.like(like)))
    items = query.order_by(FaqItem.category.asc(), FaqItem.sort_order.asc(), FaqItem.id.asc()).all()
    return render_template("admin/faqs.html", items=items, keyword=keyword)


@admin_bp.route("/faqs/create", methods=["GET", "POST"])
@admin_login_required
def create_faq():
    """新增 FAQ。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.faqs")
        if csrf_failed:
            return csrf_failed

        question = (request.form.get("question") or "").strip()
        answer = (request.form.get("answer") or "").strip()
        category = (request.form.get("category") or "").strip() or None
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/faq_form.html", item=None)

        if not question or not answer:
            flash("请填写问题与答案。", "danger")
            return render_template("admin/faq_form.html", item=None)

        item = FaqItem(
            question=question,
            answer=answer,
            category=category,
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_faq",
            target_table="faq_items",
            target_id=str(item.id),
            detail=f"新增FAQ：{item.question}",
            request_obj=request,
        )
        flash("FAQ 已新增。", "success")
        return redirect(url_for("admin.faqs"))

    return render_template("admin/faq_form.html", item=None)


@admin_bp.route("/faqs/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_faq(item_id: int):
    """编辑 FAQ。"""
    item = FaqItem.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.faqs")
        if csrf_failed:
            return csrf_failed

        question = (request.form.get("question") or "").strip()
        answer = (request.form.get("answer") or "").strip()
        category = (request.form.get("category") or "").strip() or None
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/faq_form.html", item=item)

        if not question or not answer:
            flash("请填写问题与答案。", "danger")
            return render_template("admin/faq_form.html", item=item)

        item.question = question
        item.answer = answer
        item.category = category
        item.sort_order = sort_order
        item.is_visible = is_visible
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_faq",
            target_table="faq_items",
            target_id=str(item.id),
            detail=f"更新FAQ：{item.question}",
            request_obj=request,
        )
        flash("FAQ 已更新。", "success")
        return redirect(url_for("admin.faqs"))

    return render_template("admin/faq_form.html", item=item)


@admin_bp.route("/faqs/<int:item_id>/delete", methods=["POST"])
@admin_login_required
def delete_faq(item_id: int):
    """删除 FAQ。"""
    csrf_failed = _check_csrf_or_redirect("admin.faqs")
    if csrf_failed:
        return csrf_failed

    item = FaqItem.query.get_or_404(item_id)
    question = item.question
    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_faq",
        target_table="faq_items",
        target_id=str(item_id),
        detail=f"删除FAQ：{question}",
        request_obj=request,
    )
    flash("FAQ 已删除。", "success")
    return redirect(url_for("admin.faqs"))


@admin_bp.route("/travel-infos")
@admin_login_required
def travel_infos():
    """交通住宿管理列表。"""
    keyword = (request.args.get("keyword") or "").strip()
    query = TravelInfo.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(db.or_(TravelInfo.title.like(like), TravelInfo.category.like(like), TravelInfo.content.like(like)))
    items = query.order_by(TravelInfo.category.asc(), TravelInfo.sort_order.asc(), TravelInfo.id.asc()).all()
    return render_template("admin/travel_infos.html", items=items, keyword=keyword)


@admin_bp.route("/travel-infos/create", methods=["GET", "POST"])
@admin_login_required
def create_travel_info():
    """新增交通住宿信息。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.travel_infos")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        category = (request.form.get("category") or "").strip() or "交通"
        content = (request.form.get("content") or "").strip()
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/travel_info_form.html", item=None)

        try:
            uploaded_image = _save_image_from_request(field_name="image_file", module="travel")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/travel_info_form.html", item=None)

        if not title or not content:
            flash("请填写标题与详细内容。", "danger")
            return render_template("admin/travel_info_form.html", item=None)

        item = TravelInfo(
            title=title,
            category=category,
            content=content,
            image_url=(uploaded_image["webp_url"] if uploaded_image else None),
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_travel_info",
            target_table="travel_infos",
            target_id=str(item.id),
            detail=f"新增交通住宿信息：{item.title}",
            request_obj=request,
        )
        flash("交通/住宿信息已新增。", "success")
        return redirect(url_for("admin.travel_infos"))

    return render_template("admin/travel_info_form.html", item=None)


@admin_bp.route("/travel-infos/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_travel_info(item_id: int):
    """编辑交通住宿信息。"""
    item = TravelInfo.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.travel_infos")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        category = (request.form.get("category") or "").strip() or "交通"
        content = (request.form.get("content") or "").strip()
        remove_image = (request.form.get("remove_image") or "") == "yes"
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/travel_info_form.html", item=item)

        try:
            uploaded_image = _save_image_from_request(field_name="image_file", module="travel")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/travel_info_form.html", item=item)

        if not title or not content:
            flash("请填写标题与详细内容。", "danger")
            return render_template("admin/travel_info_form.html", item=item)

        old_image_url = item.image_url
        next_image_url = item.image_url
        if remove_image:
            next_image_url = None
        if uploaded_image:
            next_image_url = uploaded_image["webp_url"]

        item.title = title
        item.category = category
        item.content = content
        item.image_url = next_image_url
        item.sort_order = sort_order
        item.is_visible = is_visible
        db.session.commit()

        if old_image_url and old_image_url != next_image_url:
            delete_generated_asset_by_webp_url(old_image_url)

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_travel_info",
            target_table="travel_infos",
            target_id=str(item.id),
            detail=f"更新交通住宿信息：{item.title}",
            request_obj=request,
        )
        flash("交通/住宿信息已更新。", "success")
        return redirect(url_for("admin.travel_infos"))

    return render_template("admin/travel_info_form.html", item=item)


@admin_bp.route("/travel-infos/<int:item_id>/delete", methods=["POST"])
@admin_login_required
def delete_travel_info(item_id: int):
    """删除交通住宿信息。"""
    csrf_failed = _check_csrf_or_redirect("admin.travel_infos")
    if csrf_failed:
        return csrf_failed

    item = TravelInfo.query.get_or_404(item_id)
    title = item.title
    old_image_url = item.image_url
    db.session.delete(item)
    db.session.commit()

    if old_image_url:
        delete_generated_asset_by_webp_url(old_image_url)

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_travel_info",
        target_table="travel_infos",
        target_id=str(item_id),
        detail=f"删除交通住宿信息：{title}",
        request_obj=request,
    )
    flash("交通/住宿信息已删除。", "success")
    return redirect(url_for("admin.travel_infos"))


@admin_bp.route("/organizers")
@admin_login_required
def organizers():
    """组织机构管理列表。"""
    ensure_organizer_units()
    keyword = (request.args.get("keyword") or "").strip()
    query = OrganizerUnit.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            db.or_(
                OrganizerUnit.unit_name.like(like),
                OrganizerUnit.short_name.like(like),
                OrganizerUnit.unit_role.like(like),
                OrganizerUnit.description.like(like),
            )
        )
    items = query.order_by(OrganizerUnit.sort_order.asc(), OrganizerUnit.id.asc()).all()
    return render_template("admin/organizers.html", items=items, keyword=keyword)


@admin_bp.route("/organizers/create", methods=["GET", "POST"])
@admin_login_required
def create_organizer():
    """新增组织机构条目。"""
    ensure_organizer_units()
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.organizers")
        if csrf_failed:
            return csrf_failed

        unit_name = (request.form.get("unit_name") or "").strip()
        short_name = (request.form.get("short_name") or "").strip() or None
        unit_role = (request.form.get("unit_role") or "").strip() or "支持单位"
        description = (request.form.get("description") or "").strip() or None
        website_url = (request.form.get("website_url") or "").strip() or None
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/organizer_form.html", item=None)

        try:
            uploaded_logo = _save_image_from_request(field_name="logo_file", module="logos")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/organizer_form.html", item=None)

        if not unit_name:
            flash("请填写单位名称。", "danger")
            return render_template("admin/organizer_form.html", item=None)

        item = OrganizerUnit(
            unit_name=unit_name,
            short_name=short_name,
            unit_role=unit_role,
            description=description,
            website_url=website_url,
            logo_url=(uploaded_logo["webp_url"] if uploaded_logo else None),
            sort_order=sort_order,
            is_visible=is_visible,
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_organizer_unit",
            target_table="organizer_units",
            target_id=str(item.id),
            detail=f"新增组织机构：{item.unit_name}",
            request_obj=request,
        )
        flash("组织机构条目已新增。", "success")
        return redirect(url_for("admin.organizers"))

    return render_template("admin/organizer_form.html", item=None)


@admin_bp.route("/organizers/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_organizer(item_id: int):
    """编辑组织机构条目。"""
    ensure_organizer_units()
    item = OrganizerUnit.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.organizers")
        if csrf_failed:
            return csrf_failed

        unit_name = (request.form.get("unit_name") or "").strip()
        short_name = (request.form.get("short_name") or "").strip() or None
        unit_role = (request.form.get("unit_role") or "").strip() or "支持单位"
        description = (request.form.get("description") or "").strip() or None
        website_url = (request.form.get("website_url") or "").strip() or None
        remove_logo = (request.form.get("remove_logo") or "") == "yes"
        is_visible = (request.form.get("is_visible") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/organizer_form.html", item=item)

        try:
            uploaded_logo = _save_image_from_request(field_name="logo_file", module="logos")
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/organizer_form.html", item=item)

        if not unit_name:
            flash("请填写单位名称。", "danger")
            return render_template("admin/organizer_form.html", item=item)

        old_logo_url = item.logo_url
        next_logo_url = item.logo_url
        if remove_logo:
            next_logo_url = None
        if uploaded_logo:
            next_logo_url = uploaded_logo["webp_url"]

        item.unit_name = unit_name
        item.short_name = short_name
        item.unit_role = unit_role
        item.description = description
        item.website_url = website_url
        item.logo_url = next_logo_url
        item.sort_order = sort_order
        item.is_visible = is_visible
        db.session.commit()

        if old_logo_url and old_logo_url != next_logo_url:
            delete_generated_asset_by_webp_url(old_logo_url)

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_organizer_unit",
            target_table="organizer_units",
            target_id=str(item.id),
            detail=f"更新组织机构：{item.unit_name}",
            request_obj=request,
        )
        flash("组织机构条目已更新。", "success")
        return redirect(url_for("admin.organizers"))

    return render_template("admin/organizer_form.html", item=item)


@admin_bp.route("/organizers/<int:item_id>/delete", methods=["POST"])
@admin_login_required
def delete_organizer(item_id: int):
    """删除组织机构条目。"""
    csrf_failed = _check_csrf_or_redirect("admin.organizers")
    if csrf_failed:
        return csrf_failed

    ensure_organizer_units()
    item = OrganizerUnit.query.get_or_404(item_id)
    unit_name = item.unit_name
    old_logo_url = item.logo_url
    db.session.delete(item)
    db.session.commit()

    if old_logo_url:
        delete_generated_asset_by_webp_url(old_logo_url)

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_organizer_unit",
        target_table="organizer_units",
        target_id=str(item_id),
        detail=f"删除组织机构：{unit_name}",
        request_obj=request,
    )
    flash("组织机构条目已删除。", "success")
    return redirect(url_for("admin.organizers"))


@admin_bp.route("/home-sections")
@admin_login_required
def home_sections():
    """首页模块配置列表。"""
    items = ensure_home_sections()
    return render_template("admin/home_sections.html", items=items)


@admin_bp.route("/home-sections/reorder", methods=["POST"])
@admin_login_required
def reorder_home_sections():
    """批量更新首页模块排序（用于拖拽排序）。"""
    csrf_failed = _check_csrf_or_redirect("admin.home_sections")
    if csrf_failed:
        return csrf_failed

    ordered_ids_raw = (request.form.get("ordered_ids") or "").strip()
    if not ordered_ids_raw:
        flash("排序数据为空，未执行更新。", "warning")
        return redirect(url_for("admin.home_sections"))

    ordered_ids: list[int] = []
    for text in ordered_ids_raw.split(","):
        text = text.strip()
        if not text:
            continue
        try:
            value = int(text)
        except ValueError:
            continue
        if value not in ordered_ids:
            ordered_ids.append(value)

    if not ordered_ids:
        flash("排序数据格式无效，请重试。", "danger")
        return redirect(url_for("admin.home_sections"))

    existing_items = HomeSection.query.filter(HomeSection.id.in_(ordered_ids)).all()
    item_map = {item.id: item for item in existing_items}

    # 按拖拽后的顺序重新赋值 sort_order（步长 10，便于后续插入）。
    for index, item_id in enumerate(ordered_ids, start=1):
        item = item_map.get(item_id)
        if item:
            item.sort_order = index * 10

    db.session.commit()
    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="reorder_home_sections",
        target_table="home_sections",
        target_id="batch",
        detail=f"首页模块排序更新：{ordered_ids_raw}",
        request_obj=request,
    )
    flash("首页模块排序已更新。", "success")
    return redirect(url_for("admin.home_sections"))


@admin_bp.route("/home-sections/<int:item_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_home_section(item_id: int):
    """编辑首页模块配置。"""
    ensure_home_sections()
    item = HomeSection.query.get_or_404(item_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.home_sections")
        if csrf_failed:
            return csrf_failed

        display_name = (request.form.get("display_name") or "").strip()
        title_override = (request.form.get("title_override") or "").strip() or None
        subtitle_override = (request.form.get("subtitle_override") or "").strip() or None
        is_enabled = (request.form.get("is_enabled") or "yes") == "yes"

        try:
            sort_order = int((request.form.get("sort_order") or "100").strip())
        except ValueError:
            flash("排序格式错误，请填写整数。", "danger")
            return render_template("admin/home_section_form.html", item=item)

        if not display_name:
            flash("请填写模块名称。", "danger")
            return render_template("admin/home_section_form.html", item=item)

        item.display_name = display_name
        item.title_override = title_override
        item.subtitle_override = subtitle_override
        item.sort_order = sort_order
        item.is_enabled = is_enabled
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_home_section",
            target_table="home_sections",
            target_id=str(item.id),
            detail=f"更新首页模块配置：{item.section_key}",
            request_obj=request,
        )
        flash("首页模块配置已更新。", "success")
        return redirect(url_for("admin.home_sections"))

    return render_template("admin/home_section_form.html", item=item)


@admin_bp.route("/assets/hero", methods=["GET", "POST"])
@admin_login_required
def hero_assets():
    """首页主视觉素材管理。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.hero_assets")
        if csrf_failed:
            return csrf_failed

        action = (request.form.get("action") or "upload").strip().lower()
        if action == "clear":
            _clear_home_hero_assets()
            write_audit_log(
                admin_id=session.get("admin_user_id"),
                action="clear_home_hero_asset",
                target_table="static_assets",
                target_id="home-hero",
                detail="清空首页主视觉素材",
                request_obj=request,
            )
            flash("首页主视觉已清空。", "success")
            return redirect(url_for("admin.hero_assets"))

        try:
            uploaded_image = _save_image_from_request(
                field_name="hero_image_file",
                module="hero",
                output_size=(1920, 1080),
                thumb_size=(480, 270),
                fixed_basename="home-hero",
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("admin/hero_asset_form.html", hero_visual=get_home_hero_visual())

        if not uploaded_image:
            flash("请选择要上传的图片文件。", "danger")
            return render_template("admin/hero_asset_form.html", hero_visual=get_home_hero_visual())

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="upload_home_hero_asset",
            target_table="static_assets",
            target_id="home-hero",
            detail=f"更新首页主视觉图：{uploaded_image['webp_url']}",
            request_obj=request,
        )
        flash("首页主视觉图已更新。", "success")
        return redirect(url_for("admin.hero_assets"))

    return render_template("admin/hero_asset_form.html", hero_visual=get_home_hero_visual())


@admin_bp.route("/announcements")
@admin_login_required
def manage_announcements():
    """公告管理列表。"""
    items = Announcement.query.order_by(Announcement.created_at.desc()).all()
    return render_template("admin/announcements.html", items=items)


@admin_bp.route("/announcements/create", methods=["GET", "POST"])
@admin_login_required
def create_announcement():
    """新增公告。"""
    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.manage_announcements")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        summary = (request.form.get("summary") or "").strip()
        content = sanitize_announcement_html((request.form.get("content") or "").strip())
        status = (request.form.get("status") or "draft").strip()
        is_top = (request.form.get("is_top") or "") == "yes"

        if not title or not content:
            flash("请填写公告标题与正文。", "danger")
            return render_template("admin/announcement_form.html", item=None)

        publish_at = datetime.now() if status == "published" else None
        item = Announcement(
            title=title,
            summary=summary or None,
            content=content,
            status=status,
            is_top=is_top,
            publish_at=publish_at,
            created_by=session.get("admin_user_id"),
        )
        db.session.add(item)
        db.session.commit()

        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="create_announcement",
            target_table="announcements",
            target_id=str(item.id),
            detail=f"创建公告：{title}",
            request_obj=request,
        )
        flash("公告创建成功。", "success")
        return redirect(url_for("admin.manage_announcements"))

    return render_template("admin/announcement_form.html", item=None)


@admin_bp.route("/announcements/<int:announcement_id>/edit", methods=["GET", "POST"])
@admin_login_required
def edit_announcement(announcement_id: int):
    """编辑公告。"""
    item = Announcement.query.get_or_404(announcement_id)

    if request.method == "POST":
        csrf_failed = _check_csrf_or_redirect("admin.manage_announcements")
        if csrf_failed:
            return csrf_failed

        title = (request.form.get("title") or "").strip()
        summary = (request.form.get("summary") or "").strip()
        content = sanitize_announcement_html((request.form.get("content") or "").strip())
        status = (request.form.get("status") or "draft").strip()
        is_top = (request.form.get("is_top") or "") == "yes"

        if not title or not content:
            flash("请填写公告标题与正文。", "danger")
            return render_template("admin/announcement_form.html", item=item)

        # 若从非发布状态切换到已发布，自动写入发布时间。
        if status == "published" and item.publish_at is None:
            item.publish_at = datetime.now()

        item.title = title
        item.summary = summary or None
        item.content = content
        item.status = status
        item.is_top = is_top

        db.session.commit()
        write_audit_log(
            admin_id=session.get("admin_user_id"),
            action="update_announcement",
            target_table="announcements",
            target_id=str(item.id),
            detail=f"更新公告：{title}",
            request_obj=request,
        )
        flash("公告已更新。", "success")
        return redirect(url_for("admin.manage_announcements"))

    return render_template("admin/announcement_form.html", item=item)


@admin_bp.route("/announcements/<int:announcement_id>/delete", methods=["POST"])
@admin_login_required
def delete_announcement(announcement_id: int):
    """删除公告。"""
    csrf_failed = _check_csrf_or_redirect("admin.manage_announcements")
    if csrf_failed:
        return csrf_failed

    item = Announcement.query.get_or_404(announcement_id)
    title = item.title
    db.session.delete(item)
    db.session.commit()

    write_audit_log(
        admin_id=session.get("admin_user_id"),
        action="delete_announcement",
        target_table="announcements",
        target_id=str(announcement_id),
        detail=f"删除公告：{title}",
        request_obj=request,
    )
    flash("公告已删除。", "success")
    return redirect(url_for("admin.manage_announcements"))
