from django.contrib import admin

from .models import (
    Application,
    ApplicationPhoto,
    Decision,
    GuidelineCitation,
    Inspection,
    StaffReport,
    WorkItem,
)


class WorkItemInline(admin.StackedInline):
    model = WorkItem
    extra = 0


class PhotoInline(admin.TabularInline):
    model = ApplicationPhoto
    extra = 0


class CitationInline(admin.TabularInline):
    model = GuidelineCitation
    extra = 0
    fields = ["section", "source", "finding", "score"]
    readonly_fields = ["score"]


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ["number", "property", "applicant_name", "status", "review_track", "submitted_at"]
    list_filter = ["status", "review_track", "source"]
    search_fields = ["number", "property__address", "applicant_name", "applicant_email"]
    readonly_fields = ["number", "token", "track_reasons"]
    inlines = [WorkItemInline, PhotoInline, CitationInline]


@admin.register(StaffReport)
class StaffReportAdmin(admin.ModelAdmin):
    list_display = ["application", "recommendation", "is_edited", "updated_at"]


class InspectionInline(admin.TabularInline):
    model = Inspection
    extra = 0


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    list_display = ["application", "outcome", "kind", "decided_on", "certificate_number", "expires_on"]
    list_filter = ["outcome", "kind"]
    search_fields = ["certificate_number", "application__number", "application__property__address"]
    inlines = [InspectionInline]


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = ["decision", "due_on", "status", "completed_on", "reminder_sent_at"]
    list_filter = ["status"]
