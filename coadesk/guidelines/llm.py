"""Optional local language model that suggests which guidelines apply.

Coadesk never needs a model to work. When ``COADESK_LLM_URL`` points at a
server speaking the OpenAI-compatible chat API (Ollama, llama.cpp, vLLM,
LM Studio), the model reads a shortlist of guideline sections and the owner's
description and names the sections it thinks apply. Its answer only adds
weight and a reason; staff always see and can remove every citation.

Nothing leaves the machine the model runs on, which matters for applicant
privacy, and the shortlist keeps prompts small enough for a modest CPU.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

SYSTEM_PROMPT = (
    "You help a small-town historic preservation commission. Given a proposed project and "
    "numbered sections of the town's design guidelines, choose the sections that a reviewer "
    "must consult. Answer with JSON only, in the form "
    '{"sections": [{"number": "2.3", "reason": "one short sentence"}]}. '
    "Use only section numbers from the list. Choose at most five."
)


class LLMError(Exception):
    pass


@dataclass(frozen=True)
class Suggestion:
    number: str
    reason: str


def is_enabled() -> bool:
    return bool(settings.COADESK_LLM_URL)


def endpoint() -> str:
    url = settings.COADESK_LLM_URL.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


def _prompt(description: str, sections) -> str:
    lines = [f"Project:\n{description.strip()}", "", "Guideline sections:"]
    for section in sections:
        lines.append(f"{section.number} {section.title}: {section.intent or section.text[:200]}")
    return "\n".join(lines)


def _parse(content: str, allowed: set[str]) -> list[Suggestion]:
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        raise LLMError("The model did not return JSON.")
    try:
        data = json.loads(match.group(0))
    except ValueError as exc:
        raise LLMError("The model returned malformed JSON.") from exc
    out: list[Suggestion] = []
    for entry in data.get("sections", []) if isinstance(data, dict) else []:
        if not isinstance(entry, dict):
            continue
        number = str(entry.get("number", "")).strip()
        reason = str(entry.get("reason", "")).strip()[:240]
        if number in allowed and number not in {s.number for s in out}:
            out.append(Suggestion(number, reason or "relevant to the described work"))
    return out[:5]


def suggest_sections(description: str, sections: Sequence) -> list[Suggestion]:
    if not is_enabled() or not sections:
        return []
    allowed = {s.number for s in sections}
    key_source = description + "|" + ",".join(sorted(allowed)) + "|" + settings.COADESK_LLM_MODEL
    cache_key = "coadesk-llm:" + hashlib.sha256(key_source.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return [Suggestion(**s) for s in cached]

    body = json.dumps(
        {
            "model": settings.COADESK_LLM_MODEL,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _prompt(description, sections)},
            ],
        }
    ).encode()
    request = urllib.request.Request(
        endpoint(), data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.COADESK_LLM_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        raise LLMError(f"Could not reach the local model: {exc}") from exc
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("Unexpected response shape from the local model.") from exc

    suggestions = _parse(content, allowed)
    cache.set(cache_key, [s.__dict__ for s in suggestions], 60 * 60)
    return suggestions
