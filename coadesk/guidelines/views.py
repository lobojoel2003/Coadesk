from __future__ import annotations

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, render

from coadesk.core.search import ranked_search

from .models import GuidelineChapter, GuidelineFigure, GuidelineSection, MinorWorkRule, WorkType


def index(request):
    q = request.GET.get("q", "").strip()
    work_type = request.GET.get("work_type", "")
    results = None
    if q:
        results = ranked_search(
            GuidelineSection.objects.select_related("chapter").prefetch_related("figures"),
            q,
            GuidelineSection.SEARCH_FIELDS,
            limit=25,
            headline_field="text",
        )
    sections = GuidelineSection.objects.prefetch_related(
        "work_types", Prefetch("figures", queryset=GuidelineFigure.objects.order_by("order", "pk"))
    )
    selected_type = None
    if work_type:
        selected_type = WorkType.objects.filter(slug=work_type).first()
        if selected_type:
            sections = sections.filter(work_types=selected_type)
    chapters = GuidelineChapter.objects.prefetch_related(Prefetch("sections", queryset=sections))
    return render(
        request,
        "guidelines/index.html",
        {
            "chapters": [c for c in chapters if c.sections.all()],
            "q": q,
            "results": results,
            "work_types": WorkType.objects.all(),
            "selected_type": selected_type,
            "rules": MinorWorkRule.objects.filter(active=True).prefetch_related("work_types"),
        },
    )


def section_detail(request, number):
    section = get_object_or_404(
        GuidelineSection.objects.select_related("chapter").prefetch_related("work_types", "figures"),
        number=number,
    )
    siblings = list(section.chapter.sections.order_by("order", "number"))
    index = next((i for i, s in enumerate(siblings) if s.pk == section.pk), 0)
    related_records = (
        section.citations.filter(application__decision__isnull=False)
        .select_related("application__property", "application__decision")
        .order_by("-application__decision__decided_on")[:6]
    )
    return render(
        request,
        "guidelines/section.html",
        {
            "section": section,
            "previous": siblings[index - 1] if index > 0 else None,
            "next": siblings[index + 1] if index + 1 < len(siblings) else None,
            "related_records": related_records,
        },
    )
