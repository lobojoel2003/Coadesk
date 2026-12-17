from __future__ import annotations

import builtins

from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.urls import reverse

from coadesk.core.search import update_search_vector


class ArchiveRecord(models.Model):
    """One decision in the commission's searchable record of precedent.

    Every final decision made in Coadesk adds a record automatically. Older
    decisions can be imported from a spreadsheet (``manage.py import_decisions``).
    """

    SEARCH_FIELDS = (("address", "A"), ("summary", "B"), ("conditions", "C"), ("certificate_number", "D"))

    class Outcome(models.TextChoices):
        APPROVED = "approved", "Approved"
        APPROVED_WITH_CONDITIONS = "approved_with_conditions", "Approved with conditions"
        DENIED = "denied", "Denied"
        WITHDRAWN = "withdrawn", "Withdrawn"
        NOT_REQUIRED = "not_required", "No certificate required"
        OTHER = "other", "Other"

    class Source(models.TextChoices):
        COADESK = "coadesk", "Decided in Coadesk"
        IMPORTED = "imported", "Imported record"

    class ReviewKind(models.TextChoices):
        ADMINISTRATIVE = "administrative", "Administrative approval"
        COMMISSION = "commission", "Commission vote"
        UNKNOWN = "unknown", "Not recorded"

    decided_on = models.DateField()
    address = models.CharField(max_length=255)
    property = models.ForeignKey(
        "properties.Property",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="archive_records",
    )
    application = models.OneToOneField(
        "applications.Application",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="archive_record",
    )
    work_types = models.ManyToManyField("guidelines.WorkType", blank=True, related_name="archive_records")
    summary = models.TextField()
    outcome = models.CharField(max_length=30, choices=Outcome.choices)
    conditions = models.TextField(blank=True)
    certificate_number = models.CharField(max_length=40, blank=True)
    review_kind = models.CharField(max_length=20, choices=ReviewKind.choices, default=ReviewKind.UNKNOWN)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.IMPORTED)
    source_reference = models.CharField(max_length=255, blank=True)
    search_vector = SearchVectorField(null=True, editable=False)

    class Meta:
        ordering = ["-decided_on", "-pk"]
        indexes = [models.Index(fields=["decided_on"]), models.Index(fields=["outcome"])]

    def __str__(self) -> str:
        return f"{self.decided_on:%Y-%m-%d} {self.address}: {self.get_outcome_display()}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        update_search_vector(self, self.SEARCH_FIELDS)

    def get_absolute_url(self) -> str:
        return reverse("archive:detail", args=[self.pk])

    @builtins.property  # the "property" field shadows the builtin here
    def is_approval(self) -> bool:
        return self.outcome in {self.Outcome.APPROVED, self.Outcome.APPROVED_WITH_CONDITIONS}

    @builtins.property  # the "property" field shadows the builtin here
    def outcome_class(self) -> str:
        return {
            self.Outcome.APPROVED: "approved",
            self.Outcome.APPROVED_WITH_CONDITIONS: "approved",
            self.Outcome.DENIED: "denied",
        }.get(self.outcome, "neutral")
