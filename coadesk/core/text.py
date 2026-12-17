"""A very small, safe text formatter for staff reports and minutes.

Staff edit reports as plain text. This turns a handful of conventions into
HTML: ``##`` headings, ``-`` bullets, ``1.`` numbered lists, ``>`` quotes and
``**bold**``. Everything is HTML-escaped first, so nothing typed into a report
can inject markup.
"""

from __future__ import annotations

import re

from django.utils.html import escape
from django.utils.safestring import SafeString, mark_safe

BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
NUMBERED_RE = re.compile(r"^\d+[.)]\s+")


def _inline(text: str) -> str:
    return BOLD_RE.sub(r"<strong>\1</strong>", escape(text))


def render(text: str) -> SafeString:
    html: list[str] = []
    paragraph: list[str] = []
    list_kind: str | None = None
    quote: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            html.append("<p>" + " ".join(_inline(p) for p in paragraph) + "</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal list_kind
        if list_kind:
            html.append(f"</{list_kind}>")
            list_kind = None

    def flush_quote() -> None:
        if quote:
            html.append("<blockquote>" + " ".join(_inline(q) for q in quote) + "</blockquote>")
            quote.clear()

    def flush_all() -> None:
        flush_paragraph()
        close_list()
        flush_quote()

    for raw in (text or "").splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            flush_all()
            continue
        if stripped.startswith("### "):
            flush_all()
            html.append(f"<h4>{_inline(stripped[4:])}</h4>")
        elif stripped.startswith("## "):
            flush_all()
            html.append(f"<h3>{_inline(stripped[3:])}</h3>")
        elif stripped.startswith("> "):
            flush_paragraph()
            close_list()
            quote.append(stripped[2:])
        elif stripped.startswith(("- ", "* ")):
            flush_paragraph()
            flush_quote()
            if list_kind != "ul":
                close_list()
                html.append("<ul>")
                list_kind = "ul"
            html.append(f"<li>{_inline(stripped[2:])}</li>")
        elif NUMBERED_RE.match(stripped):
            flush_paragraph()
            flush_quote()
            if list_kind != "ol":
                close_list()
                html.append("<ol>")
                list_kind = "ol"
            html.append(f"<li>{_inline(NUMBERED_RE.sub('', stripped))}</li>")
        else:
            close_list()
            flush_quote()
            paragraph.append(stripped)
    flush_all()
    return mark_safe("\n".join(html))
