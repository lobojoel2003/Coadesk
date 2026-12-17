from django.contrib import admin

from .models import District, Property


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ["name", "designated_on"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ["address", "status", "architectural_style", "construction_date", "district"]
    list_filter = ["status", "district"]
    search_fields = ["address", "parcel_id", "architectural_style"]
    prepopulated_fields = {"slug": ["address"]}
