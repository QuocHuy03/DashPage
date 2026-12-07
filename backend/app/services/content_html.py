"""Noi dung bai viet la HTML (F-G-03, F-G-13).

posts.body luu HTML, vi:
  - editor la WYSIWYG (TinyMCE) -> ra HTML;
  - WordPress REST nhan `content` la HTML. Truoc day AI viet markdown va day
    nguyen len WP -> bai hien ky tu '#', '**'.

Moi duong vao posts.body deu di qua `clean_html` (whitelist) — HTML tu client
la du lieu nguoi dung, se hien tren WordPress cong khai va trong man duyet bai.
"""

from __future__ import annotations

import re

import nh3
from markdown_it import MarkdownIt

from app.core.config import settings

# The duoc phep trong than bai. Khong co script/style/iframe/form/on*.
ALLOWED_TAGS = {
    "p", "br", "hr", "span", "div",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "strong", "b", "em", "i", "u", "s", "del", "sub", "sup", "mark", "small",
    "blockquote", "pre", "code",
    "ul", "ol", "li",
    "a", "img", "figure", "figcaption",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption",
}
ALLOWED_ATTRS = {
    "*": {"class", "style"},
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height", "loading"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan"},
    "ol": {"start"},
}
URL_SCHEMES = {"http", "https", "mailto"}

_md = MarkdownIt("commonmark", {"html": False, "linkify": False}).enable("table")
_TAG = re.compile(r"<\s*(p|h[1-6]|ul|ol|li|div|br|img|a|strong|em|table|blockquote)\b", re.I)
_MD_HINT = re.compile(r"(^|\n)\s*(#{1,6}\s|[-*+]\s|\d+\.\s|>\s)|\*\*[^*]+\*\*", re.M)


def clean_html(html: str | None) -> str:
    """Loc HTML theo whitelist. `rel` cua the a do nh3 dat (noopener noreferrer)."""
    if not html:
        return ""
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        url_schemes=URL_SCHEMES,
        link_rel="noopener noreferrer",
        strip_comments=True,
    )


def looks_like_markdown(text: str | None) -> bool:
    """Body cu / output AI: chua co the HTML nao nhung co dau hieu markdown."""
    if not text or _TAG.search(text):
        return False
    return bool(_MD_HINT.search(text))


def markdown_to_html(text: str | None) -> str:
    """Markdown -> HTML da loc. HTML tho trong markdown bi tat (html=False)."""
    return clean_html(_md.render(text or ""))


def to_post_html(text: str | None) -> str:
    """Bat ky noi dung nao sap vao posts.body: chua co the HTML thi doi qua markdown, roi luon loc.

    Van ban tron go tay (khong the nao) cung di qua markdown de xuong dong thanh
    doan <p>, thay vi dinh lien mot cuc tren WordPress.
    """
    if not text:
        return ""
    if not _TAG.search(text):
        return markdown_to_html(text)
    return clean_html(text)


def text_word_count(html: str | None) -> int:
    """Dem tu tren chu that, khong dem the HTML."""
    plain = nh3.clean(html or "", tags=set())
    return len(plain.split())


def absolutize_media(html: str | None) -> str:
    """'/api/media/..' -> 'https://dashboard/api/media/..' truoc khi day len WordPress.

    WordPress nam o domain khac; duong dan tuong doi se tro vao chinh site WP.
    Chua cau hinh PUBLIC_BASE_URL thi giu nguyen (anh se vo tren WP — xem .env.example).
    """
    if not html or not settings.public_base_url:
        return html or ""
    base = settings.public_base_url.rstrip("/")
    prefix = settings.media_url.rstrip("/")
    return re.sub(
        rf'(src|href)=(["\']){re.escape(prefix)}/',
        lambda m: f"{m.group(1)}={m.group(2)}{base}{prefix}/",
        html,
    )
