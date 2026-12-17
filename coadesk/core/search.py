"""Full-text search helpers.

PostgreSQL is the production database and gets real full-text search: a stored,
weighted ``tsvector`` per row, a GIN index and ``ts_rank``. SQLite (handy for a
quick trial) falls back to a small term-overlap ranking in Python so every
feature still works, just with a plainer ranking.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import reduce
from operator import or_

from django.conf import settings
from django.db import connection
from django.db.models import F, Model, QuerySet
from django.utils.html import escape
from django.utils.safestring import mark_safe

WORD_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "this",
        "those",
        "to",
        "was",
        "we",
        "were",
        "will",
        "with",
        "would",
        "should",
        "could",
        "my",
        "your",
        "i",
        "me",
        "you",
        "he",
        "she",
        "they",
        "his",
        "her",
        "not",
        "no",
        "yes",
        "so",
        "if",
        "than",
        "too",
        "very",
        "also",
        "any",
        "all",
        "each",
        "some",
        "such",
        "own",
        "same",
        "just",
        "about",
        "over",
        "under",
        "up",
        "down",
        "out",
        "off",
        "again",
    ]
)

WEIGHTS = {"A": 1.0, "B": 0.6, "C": 0.3, "D": 0.1}

# ts_headline copies the stored text verbatim, so highlight with sentinel
# characters, escape the result, then turn the sentinels into <mark> tags.
MARK_START = "\u27e6"
MARK_STOP = "\u27e7"


def safe_headline(raw: str) -> str:
    if not raw:
        return ""
    html = escape(raw).replace(MARK_START, "<mark>").replace(MARK_STOP, "</mark>")
    return mark_safe(html)


def is_postgres() -> bool:
    return connection.vendor == "postgresql"


def stem(word: str) -> str:
    """A deliberately tiny English stemmer, enough to match window/windows."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            if suffix == "ies":
                return word[: -len(suffix)] + "y"
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    words = WORD_RE.findall((text or "").lower())
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


def python_rank(query_terms: Sequence[str], weighted_texts: dict[str, str]) -> float:
    """Score a document for the given terms: weighted, saturating term overlap."""
    if not query_terms:
        return 0.0
    wanted = set(query_terms)
    score = 0.0
    for weight, text in weighted_texts.items():
        terms = tokenize(text)
        if not terms:
            continue
        counts: dict[str, int] = {}
        for term in terms:
            if term in wanted:
                counts[term] = counts.get(term, 0) + 1
        for count in counts.values():
            score += WEIGHTS.get(weight, 0.1) * (1 - 0.5**count)
    return score / len(wanted)


def or_query(text: str):
    """Build a PostgreSQL query that matches any meaningful word in ``text``."""
    from django.contrib.postgres.search import SearchQuery

    config = settings.COADESK_SEARCH_CONFIG
    terms = [w for w in WORD_RE.findall((text or "").lower()) if w not in STOPWORDS]
    if not terms:
        return None
    unique = list(dict.fromkeys(terms))[:32]
    return reduce(or_, (SearchQuery(t, config=config, search_type="plain") for t in unique))


def update_search_vector(instance: Model, weighted_fields: Iterable[tuple[str, str]]) -> None:
    """Recompute and store ``instance.search_vector`` (PostgreSQL only)."""
    if not is_postgres() or instance.pk is None:
        return
    from django.contrib.postgres.search import SearchVector

    config = settings.COADESK_SEARCH_CONFIG
    vector = reduce(
        lambda a, b: a + b,
        (SearchVector(field, weight=weight, config=config) for field, weight in weighted_fields),
    )
    type(instance).objects.filter(pk=instance.pk).update(search_vector=vector)


@dataclass
class Hit:
    obj: Model
    rank: float
    headline: str = ""


def ranked_search(
    queryset: QuerySet,
    text: str,
    weighted_fields: Sequence[tuple[str, str]],
    *,
    limit: int = 20,
    headline_field: str | None = None,
    require_all: bool = False,
) -> list[Hit]:
    """Rank ``queryset`` against free text. Returns at most ``limit`` hits."""
    text = (text or "").strip()
    if not text:
        return []
    if is_postgres():
        from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank

        config = settings.COADESK_SEARCH_CONFIG
        if require_all:
            query = SearchQuery(text, config=config, search_type="websearch")
        else:
            query = or_query(text)
            if query is None:
                return []
        qs = queryset.filter(search_vector=query).annotate(rank=SearchRank(F("search_vector"), query))
        if headline_field:
            qs = qs.annotate(
                headline=SearchHeadline(
                    headline_field,
                    query,
                    config=config,
                    start_sel=MARK_START,
                    stop_sel=MARK_STOP,
                    max_words=40,
                    min_words=15,
                )
            )
        return [
            Hit(obj, float(obj.rank), safe_headline(getattr(obj, "headline", "") or ""))
            for obj in qs.order_by("-rank", "pk")[:limit]
        ]

    terms = list(dict.fromkeys(tokenize(text)))
    if not terms:
        return []
    hits = []
    for obj in queryset:
        texts = {}
        for field, weight in weighted_fields:
            texts[weight] = f"{texts.get(weight, '')} {getattr(obj, field, '') or ''}"
        if require_all:
            doc = set(tokenize(" ".join(texts.values())))
            if not set(terms) <= doc:
                continue
        rank = python_rank(terms, texts)
        if rank > 0:
            hits.append(Hit(obj, rank))
    hits.sort(key=lambda h: (-h.rank, h.obj.pk))
    return hits[:limit]
