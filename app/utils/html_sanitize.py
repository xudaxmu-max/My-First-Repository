"""HTML 内容清洗工具。"""

from __future__ import annotations

import bleach

# 公告富文本白名单标签（覆盖常见排版需求）。
ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "ul",
    "ol",
    "li",
    "blockquote",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "a",
    "span",
]

# 允许的 HTML 属性。
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "span": ["class"],
}

# 允许协议，避免 javascript: 注入。
ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def sanitize_announcement_html(raw_html: str) -> str:
    """清洗公告富文本 HTML，移除潜在危险标签与属性。"""
    cleaned = bleach.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    # 自动为可点击链接补全 rel，减少反向 tabnabbing 风险。
    return bleach.linkify(cleaned)

