from __future__ import annotations

from django.contrib.postgres.search import SearchVectorField
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from coadesk.core.search import update_search_vector

from .constants import Action, Elevation, Review


def _check_choice_list(value, choices) -> None:
    allowed = {v for v, _ in choices}
    if not isinstance(value, list) or any(v not in allowed for v in value):
        raise ValidationError(f"Use a list drawn from: {', '.join(sorted(allowed))}.")


def validate_elevations(value) -> None:
    _check_choice_list(value, Elevation.choices)


def validate_actions(value) -> None:
    _check_choice_list(value, Action.choices)


def split_terms(value: str) -> list[str]:
    return [t.strip().lower() for t in (value or "").split(",") if t.strip()]


class WorkType(models.Model):
    """A kind of work an owner can propose: windows, roofing, fences..."""

    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=80, blank=True)
    description = models.CharField(max_length=255, blank=True)
    synonyms = models.CharField(
        max_length=500,
        blank=True,
        help_text="Comma-separated words that signal this work type (used for imports and search).",
    )
    default_review = models.CharField(
        max_length=20,
        choices=Review.choices,
        default=Review.FULL,
        help_text="Review track when no minor-works rule applies.",
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self) -> str:
        return self.name

    @property
    def synonym_list(self) -> list[str]:
        return split_terms(self.synonyms)


class GuidelineChapter(models.Model):
    number = models.PositiveSmallIntegerField(unique=True)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    summary = models.TextField(blank=True)

    class Meta:
        ordering = ["number"]

    def __str__(self) -> str:
        return f"{self.number}. {self.title}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("guidelines:index") + f"#chapter-{self.number}"


class GuidelineSection(models.Model):
    """One citable section of the town's design guidelines, stored as structure."""

    SEARCH_FIELDS = (("number", "A"), ("title", "A"), ("keywords", "A"), ("intent", "B"), ("text", "C"))

    chapter = models.ForeignKey(GuidelineChapter, on_delete=models.CASCADE, related_name="sections")
    number = models.CharField(max_length=20, unique=True, help_text='Citation number, e.g. "2.3".')
    title = models.CharField(max_length=200)
    intent = models.TextField(blank=True, help_text="Why the guideline exists.")
    text = models.TextField(help_text="The standards, one per line.")
    work_types = models.ManyToManyField(WorkType, blank=True, related_name="sections")
    elevations = models.JSONField(
        default=list,
        blank=True,
        validators=[validate_elevations],
        help_text="Elevations this section speaks to. Empty means all.",
    )
    actions = models.JSONField(
        default=list,
        blank=True,
        validators=[validate_actions],
        help_text="Actions this section speaks to. Empty means all.",
    )
    keywords = models.CharField(max_length=500, blank=True)
    discouraged_materials = models.CharField(
        max_length=500,
        blank=True,
        help_text="Comma-separated materials or treatments the section discourages, e.g. vinyl.",
    )
    standard_condition = models.TextField(
        blank=True, help_text="Condition staff usually attach when approving work under it."
    )
    applies_generally = models.BooleanField(
        default=False, help_text="A general principle cited in every full review."
    )
    order = models.PositiveIntegerField(default=0)
    search_vector = SearchVectorField(null=True, editable=False)

    class Meta:
        ordering = ["chapter__number", "order", "number"]

    def __str__(self) -> str:
        return self.citation

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        update_search_vector(self, self.SEARCH_FIELDS)

    def get_absolute_url(self) -> str:
        return reverse("guidelines:section", args=[self.number])

    @property
    def citation(self) -> str:
        return f"{self.number} {self.title}"

    @property
    def standards(self) -> list[str]:
        return [line.strip().lstrip("-•* ").strip() for line in self.text.splitlines() if line.strip()]

    @property
    def discouraged_list(self) -> list[str]:
        return split_terms(self.discouraged_materials)

    @property
    def lead_figure(self):
        figures = getattr(self, "_prefetched_objects_cache", {}).get("figures")
        if figures is not None:
            return figures[0] if figures else None
        return self.figures.first()


class GuidelineFigure(models.Model):
    class Kind(models.TextChoices):
        APPROPRIATE = "appropriate", "Appropriate"
        INAPPROPRIATE = "inappropriate", "Not appropriate"
        ILLUSTRATION = "illustration", "Illustration"

    section = models.ForeignKey(GuidelineSection, on_delete=models.CASCADE, related_name="figures")
    image = models.ImageField(upload_to="guidelines/")
    caption = models.CharField(max_length=300)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ILLUSTRATION)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return self.caption


class MinorWorkRule(models.Model):
    """A rule from the ordinance that lets staff approve work without a hearing.

    A work item satisfies the rule when every condition holds. Empty lists mean
    "any". The rule grants its ``track`` (administrative approval, or no
    certificate needed at all).
    """

    code = models.CharField(max_length=20, unique=True, help_text='Short code, e.g. "MW-3".')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    ordinance_reference = models.CharField(max_length=200, blank=True)
    track = models.CharField(
        max_length=20,
        choices=[
            (Review.NONE.value, Review.NONE.label),
            (Review.ADMINISTRATIVE.value, Review.ADMINISTRATIVE.label),
        ],
        default=Review.ADMINISTRATIVE,
    )
    work_types = models.ManyToManyField(WorkType, related_name="minor_work_rules")
    actions = models.JSONField(default=list, blank=True, validators=[validate_actions])
    elevations = models.JSONField(default=list, blank=True, validators=[validate_elevations])
    property_statuses = models.JSONField(
        default=list,
        blank=True,
        help_text="Property statuses the rule covers. Empty means all.",
    )
    requires_in_kind = models.BooleanField(
        default=False, help_text="Only when the work matches the existing material and design."
    )
    requires_not_visible = models.BooleanField(
        default=False, help_text="Only when the work cannot be seen from a public street."
    )
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]

    def __str__(self) -> str:
        return f"{self.code} {self.title}"

    @property
    def citation(self) -> str:
        ref = f" ({self.ordinance_reference})" if self.ordinance_reference else ""
        return f"{self.code} {self.title}{ref}"
