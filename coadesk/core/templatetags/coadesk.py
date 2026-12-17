from django import template
from django.utils.html import format_html

from coadesk.core.text import render as render_text

register = template.Library()

TRACK_LABELS = {
    "none": ("No certificate needed", "track-none"),
    "administrative": ("Administrative approval", "track-administrative"),
    "full": ("Full commission review", "track-full"),
}


@register.filter
def reporttext(value):
    """Render staff-report conventions (##, -, >, **) as safe HTML."""
    return render_text(value or "")


@register.simple_tag
def track_badge(track):
    label, css = TRACK_LABELS.get(track, (track, "track-full"))
    return format_html('<span class="badge {}">{}</span>', css, label)


@register.filter
def finding_class(value):
    return {
        "consistent": "ok",
        "inconsistent": "bad",
        "needs_info": "warn",
        "not_applicable": "muted",
    }.get(value or "", "muted")


@register.filter
def initials(name):
    parts = [p for p in (name or "").split() if p]
    return "".join(p[0] for p in parts[:2]).upper()


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None
