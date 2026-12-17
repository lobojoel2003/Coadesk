from django.contrib import admin

from .models import AgendaItem, Meeting


class AgendaItemInline(admin.TabularInline):
    model = AgendaItem
    extra = 0
    fields = ["order", "application", "outcome", "votes_for", "votes_against", "abstentions"]


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ["__str__", "starts_at", "status", "minutes_approved"]
    list_filter = ["status", "minutes_approved"]
    inlines = [AgendaItemInline]
