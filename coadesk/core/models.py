from __future__ import annotations

from django.db import models, transaction
from django.db.models import F

DEFAULT_APPEAL_NOTICE = (
    "An applicant aggrieved by a decision of the Commission may appeal as provided in "
    "the local historic preservation ordinance. Work must match the approved plans; "
    "changes to the approved work require a new or amended certificate."
)


class Commission(models.Model):
    """The commission that runs this Coadesk site. There is exactly one."""

    name = models.CharField(max_length=200, default="Historic Preservation Commission")
    municipality = models.CharField(max_length=200, blank=True)
    ordinance_citation = models.CharField(
        max_length=255,
        blank=True,
        help_text="The ordinance that gives the commission its authority, cited on certificates.",
    )
    intro = models.TextField(
        blank=True,
        help_text="Short welcome shown on the home page.",
    )
    address = models.TextField(blank=True)
    email = models.EmailField(blank=True, help_text="Receives new-application notices.")
    phone = models.CharField(max_length=40, blank=True)
    website = models.URLField(blank=True)
    chair_name = models.CharField(max_length=120, blank=True)
    staff_name = models.CharField(max_length=120, blank=True)
    staff_title = models.CharField(max_length=120, blank=True, default="Commission staff")
    meeting_schedule = models.CharField(max_length=255, blank=True)

    certificate_valid_days = models.PositiveIntegerField(
        default=365, help_text="How long an approved certificate stays valid."
    )
    inspection_days = models.PositiveIntegerField(
        default=180,
        help_text="Default days after approval to schedule the follow-up inspection.",
    )
    reminder_lead_days = models.PositiveIntegerField(
        default=7, help_text="Days before an inspection is due to send the reminder."
    )
    appeal_notice = models.TextField(blank=True, default=DEFAULT_APPEAL_NOTICE)

    map_center_lat = models.DecimalField(max_digits=9, decimal_places=6, default=42.0)
    map_center_lng = models.DecimalField(max_digits=9, decimal_places=6, default=-74.0)
    map_zoom = models.PositiveSmallIntegerField(default=16)
    map_show_tiles = models.BooleanField(
        default=True,
        help_text="Show the base map tiles under the district. Turn off for an offline plan view.",
    )

    class Meta:
        verbose_name = "commission settings"
        verbose_name_plural = "commission settings"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> Commission:
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Sequence(models.Model):
    """Gap-free counters for human-readable numbers such as ``2026-014``."""

    key = models.CharField(max_length=60, unique=True)
    value = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.key}={self.value}"

    @classmethod
    def next_value(cls, key: str) -> int:
        with transaction.atomic():
            seq, _ = cls.objects.select_for_update().get_or_create(key=key)
            cls.objects.filter(pk=seq.pk).update(value=F("value") + 1)
            seq.refresh_from_db(fields=["value"])
            return seq.value
