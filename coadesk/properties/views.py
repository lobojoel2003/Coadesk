from __future__ import annotations

from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from coadesk.applications.models import Application
from coadesk.archive.models import ArchiveRecord

from .models import District, Property


def property_list(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    properties = Property.objects.select_related("district")
    if q:
        properties = properties.filter(
            Q(address__icontains=q) | Q(parcel_id__icontains=q) | Q(architectural_style__icontains=q)
        )
    if status in Property.Status.values:
        properties = properties.filter(status=status)
    return render(
        request,
        "properties/list.html",
        {
            "properties": properties,
            "q": q,
            "status": status,
            "statuses": Property.Status.choices,
            "district": District.objects.first(),
        },
    )


def property_detail(request, slug):
    prop = get_object_or_404(Property.objects.select_related("district"), slug=slug)
    records = ArchiveRecord.objects.filter(
        Q(property=prop) | Q(address__iexact=prop.address)
    ).prefetch_related("work_types")
    open_applications = prop.applications.filter(status__in=Application.OPEN_STATUSES)
    return render(
        request,
        "properties/detail.html",
        {"property": prop, "records": records, "open_applications": open_applications},
    )


@require_GET
def geojson(request):
    district = District.objects.first()
    features = [p.geojson_feature() for p in Property.objects.all()]
    payload = {
        "type": "FeatureCollection",
        "features": [f for f in features if f["geometry"]],
        "district": {
            "name": district.name if district else "",
            "boundary": district.boundary if district else None,
            "streets": district.streets if district else None,
        },
    }
    response = JsonResponse(payload)
    response["Cache-Control"] = "public, max-age=300"
    return response
