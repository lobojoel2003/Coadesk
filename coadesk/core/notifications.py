"""Plain-text email to applicants and staff."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from .models import Commission

logger = logging.getLogger(__name__)


def absolute_url(path: str, base_url: str | None = None) -> str:
    base = (base_url or settings.COADESK_BASE_URL or "http://localhost:8000").rstrip("/")
    return f"{base}{path}"


def send(template: str, recipients: list[str], context: dict) -> bool:
    recipients = [r for r in recipients if r]
    if not recipients:
        return False
    commission = Commission.load()
    context = {"commission": commission, **context}
    subject = render_to_string(f"emails/{template}_subject.txt", context).strip().replace("\n", " ")
    body = render_to_string(f"emails/{template}.txt", context)
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients)
    except Exception:  # pragma: no cover - mail failures must never break a workflow
        logger.exception("Could not send %s email to %s", template, recipients)
        return False
    return True
