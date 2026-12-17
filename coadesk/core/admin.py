from django.contrib import admin

from .models import Commission


@admin.register(Commission)
class CommissionAdmin(admin.ModelAdmin):
    fieldsets = [
        (None, {"fields": ["name", "municipality", "ordinance_citation", "intro"]}),
        ("Contact", {"fields": ["address", "email", "phone", "website", "meeting_schedule"]}),
        ("People", {"fields": ["chair_name", "staff_name", "staff_title"]}),
        (
            "Certificates and inspections",
            {"fields": ["certificate_valid_days", "inspection_days", "reminder_lead_days", "appeal_notice"]},
        ),
        ("Map", {"fields": ["map_center_lat", "map_center_lng", "map_zoom", "map_show_tiles"]}),
    ]

    def has_add_permission(self, request):
        return not Commission.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
