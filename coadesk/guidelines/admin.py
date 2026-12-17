from django.contrib import admin

from .models import GuidelineChapter, GuidelineFigure, GuidelineSection, MinorWorkRule, WorkType


@admin.register(WorkType)
class WorkTypeAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "default_review", "order"]
    list_editable = ["order"]
    list_filter = ["category", "default_review"]
    prepopulated_fields = {"slug": ["name"]}
    search_fields = ["name", "synonyms"]


class SectionInline(admin.TabularInline):
    model = GuidelineSection
    fields = ["number", "title", "order"]
    extra = 0
    show_change_link = True


@admin.register(GuidelineChapter)
class GuidelineChapterAdmin(admin.ModelAdmin):
    list_display = ["number", "title"]
    prepopulated_fields = {"slug": ["title"]}
    inlines = [SectionInline]


class FigureInline(admin.TabularInline):
    model = GuidelineFigure
    extra = 0


@admin.register(GuidelineSection)
class GuidelineSectionAdmin(admin.ModelAdmin):
    list_display = ["number", "title", "chapter", "applies_generally"]
    list_filter = ["chapter", "work_types", "applies_generally"]
    search_fields = ["number", "title", "text", "keywords"]
    filter_horizontal = ["work_types"]
    inlines = [FigureInline]
    fieldsets = [
        (None, {"fields": ["chapter", "number", "title", "order", "intent", "text"]}),
        (
            "Matching",
            {"fields": ["work_types", "elevations", "actions", "keywords", "discouraged_materials"]},
        ),
        ("Review", {"fields": ["standard_condition", "applies_generally"]}),
    ]


@admin.register(MinorWorkRule)
class MinorWorkRuleAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "track", "requires_in_kind", "requires_not_visible", "active"]
    list_filter = ["track", "active"]
    filter_horizontal = ["work_types"]
