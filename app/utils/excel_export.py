"""Excel 导出工具函数。"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.models import Registration, Submission


def _apply_common_style(ws) -> None:
    """为工作表应用统一样式。"""
    header_fill = PatternFill("solid", fgColor="1F5F86")
    header_font = Font(color="FFFFFF", bold=True)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # 让内容列宽自适应（按字符长度粗略估算）。
    for col in ws.columns:
        max_length = 8
        col_idx = col[0].column
        for cell in col:
            text = str(cell.value) if cell.value is not None else ""
            max_length = max(max_length, len(text))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 2, 60)

    ws.freeze_panes = "A2"


def _to_excel_bytes(workbook: Workbook) -> BytesIO:
    """将工作簿写入内存并返回字节流。"""
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output


def build_registrations_excel(records: Iterable[Registration]) -> BytesIO:
    """将报名记录导出为 Excel 字节流。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "报名信息"

    headers = [
        "ID",
        "姓名",
        "性别",
        "学校/单位",
        "身份",
        "联系方式",
        "邮箱",
        "是否作报告",
        "是否投稿",
        "备注",
        "状态",
        "提交时间",
        "更新时间",
    ]
    ws.append(headers)

    for item in records:
        ws.append(
            [
                item.id,
                item.name,
                item.gender,
                item.organization,
                item.identity,
                item.phone,
                item.email,
                "是" if item.is_speaker else "否",
                "是" if item.is_submitter else "否",
                item.remark or "",
                item.status,
                item.created_at.strftime("%Y-%m-%d %H:%M:%S") if item.created_at else "",
                item.updated_at.strftime("%Y-%m-%d %H:%M:%S") if item.updated_at else "",
            ]
        )

    _apply_common_style(ws)
    return _to_excel_bytes(wb)


def build_submissions_excel(records: Iterable[Submission]) -> BytesIO:
    """将投稿记录导出为 Excel 字节流。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "投稿信息"

    headers = [
        "ID",
        "作者姓名",
        "所在单位",
        "联系方式",
        "邮箱",
        "报告题目",
        "研究方向",
        "议题归属",
        "摘要内容",
        "附件数量",
        "附件原文件名",
        "评审状态",
        "提交时间",
        "更新时间",
    ]
    ws.append(headers)

    for item in records:
        file_names = "；".join([f.original_name for f in item.files]) if item.files else ""
        ws.append(
            [
                item.id,
                item.author_name,
                item.organization,
                item.phone,
                item.email,
                item.title,
                item.research_direction,
                item.topic_track or "",
                item.abstract,
                len(item.files),
                file_names,
                item.review_status,
                item.created_at.strftime("%Y-%m-%d %H:%M:%S") if item.created_at else "",
                item.updated_at.strftime("%Y-%m-%d %H:%M:%S") if item.updated_at else "",
            ]
        )

    _apply_common_style(ws)
    return _to_excel_bytes(wb)

