from __future__ import annotations

import csv

from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from coadesk.core.search import ranked_search

from .forms import ArchiveSearchForm
from .models import ArchiveRecord


def _filtered(form: ArchiveSearchForm):
    records = ArchiveRecord.objects.select_related("property").prefetch_related("work_types")
    if not form.is_valid():
        return records, ""
    data = form.cleaned_data
    if data.get("work_type"):
        records = records.filter(work_types=data["work_type"])
    if data.get("outcome"):
        records = records.filter(outcome=data["outcome"])
    if data.get("year"):
        records = records.filter(decided_on__year=data["year"])
    return records, data.get("q", "")


def search(request):
    form = ArchiveSearchForm(request.GET or None)
    records, q = _filtered(form)
    headlines = {}
    if q:
        hits = ranked_search(records, q, ArchiveRecord.SEARCH_FIELDS, limit=200, headline_field="summary")
        results = [h.obj for h in hits]
        headlines = {h.obj.pk: h.headline for h in hits if h.headline}
    else:
        results = records
    page = Paginator(results, 20).get_page(request.GET.get("page"))
    for record in page:
        record.headline = headlines.get(record.pk, "")
    outcome_counts = dict(
        ArchiveRecord.objects.values_list("outcome").annotate(n=Count("pk")).values_list("outcome", "n")
    )
    querystring = request.GET.copy()
    querystring.pop("page", None)
    return render(
        request,
        "archive/search.html",
        {
            "form": form,
            "page": page,
            "q": q,
            "total": ArchiveRecord.objects.count(),
            "outcome_counts": [
                (label, outcome_counts.get(value, 0)) for value, label in ArchiveRecord.Outcome.choices
            ],
            "querystring": querystring.urlencode(),
        },
    )


def detail(request, pk):
    record = get_object_or_404(
        ArchiveRecord.objects.select_related("property", "application").prefetch_related("work_types"), pk=pk
    )
    citations = []
    if record.application_id:
        citations = record.application.citations.select_related("section").exclude(finding="not_applicable")
    return render(request, "archive/detail.html", {"record": record, "citations": citations})


EXPORT_FIELDS = [
    "decided_on",
    "address",
    "work_types",
    "outcome",
    "review_kind",
    "certificate_number",
    "summary",
    "conditions",
    "source",
]


def _row(record: ArchiveRecord) -> dict:
    return {
        "decided_on": record.decided_on.isoformat(),
        "address": record.address,
        "work_types": ";".join(wt.slug for wt in record.work_types.all()),
        "outcome": record.outcome,
        "review_kind": record.review_kind,
        "certificate_number": record.certificate_number,
        "summary": record.summary,
        "conditions": record.conditions,
        "source": record.source,
    }


@require_GET
def export_csv(request):
    form = ArchiveSearchForm(request.GET or None)
    records, _ = _filtered(form)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="coadesk-decisions.csv"'
    writer = csv.DictWriter(response, fieldnames=EXPORT_FIELDS)
    writer.writeheader()
    for record in records.order_by("decided_on", "pk"):
        writer.writerow(_row(record))
    return response


@require_GET
def export_json(request):
    form = ArchiveSearchForm(request.GET or None)
    records, _ = _filtered(form)
    return JsonResponse({"decisions": [_row(r) for r in records.order_by("decided_on", "pk")]})
