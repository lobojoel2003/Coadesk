from django.contrib import admin

from .models import ArchiveRecord


@admin.register(ArchiveRecord)
class ArchiveRecordAdmin(admin.ModelAdmin):
    list_display = ["decided_on", "address", "outcome", "certificate_number", "source"]
    list_filter = ["outcome", "source", "review_kind", "work_types"]
    search_fields = ["address", "summary", "certificate_number"]
    filter_horizontal = ["work_types"]
    date_hierarchy = "decided_on"
