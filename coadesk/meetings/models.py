from __future__ import annotations

from django.db import models
from django.urls import reverse
from django.utils import timezone


class Meeting(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        HELD = "held", "Held"
        CANCELLED = "cancelled", "Cancelled"

    starts_at = models.DateTimeField()
    location = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    members_present = models.TextField(blank=True, help_text="One name per line.")
    members_absent = models.TextField(blank=True, help_text="One name per line.")
    notes = models.TextField(blank=True, help_text="Other business, public comment, adjournment.")
    minutes = models.TextField(blank=True)
    minutes_generated_at = models.DateTimeField(null=True, blank=True)
    minutes_approved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self) -> str:
        local = timezone.localtime(self.starts_at)
        return f"Meeting of {local:%B} {local.day}, {local.year}"

    def get_absolute_url(self) -> str:
        return reverse("meetings:detail", args=[self.pk])

    def get_public_url(self) -> str:
        return reverse("meetings:public_detail", args=[self.pk])

    @property
    def is_upcoming(self) -> bool:
        return self.status == self.Status.SCHEDULED and self.starts_at >= timezone.now()

    @property
    def present_list(self) -> list[str]:
        return [n.strip() for n in self.members_present.splitlines() if n.strip()]

    @property
    def absent_list(self) -> list[str]:
        return [n.strip() for n in self.members_absent.splitlines() if n.strip()]


class AgendaItem(models.Model):
    class Outcome(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        APPROVED_WITH_CONDITIONS = "approved_with_conditions", "Approved with conditions"
        DENIED = "denied", "Denied"
        CONTINUED = "continued", "Continued to a later meeting"
        WITHDRAWN = "withdrawn", "Withdrawn"

    FINAL_DECISIONS = (Outcome.APPROVED, Outcome.APPROVED_WITH_CONDITIONS, Outcome.DENIED)

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="items")
    application = models.ForeignKey(
        "applications.Application", on_delete=models.CASCADE, related_name="agenda_items"
    )
    order = models.PositiveSmallIntegerField(default=0)
    outcome = models.CharField(max_length=30, choices=Outcome.choices, default=Outcome.PENDING)
    discussion = models.TextField(blank=True)
    motion = models.TextField(blank=True)
    moved_by = models.CharField(max_length=120, blank=True)
    seconded_by = models.CharField(max_length=120, blank=True)
    votes_for = models.PositiveSmallIntegerField(default=0)
    votes_against = models.PositiveSmallIntegerField(default=0)
    abstentions = models.PositiveSmallIntegerField(default=0)
    conditions = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [models.UniqueConstraint(fields=["meeting", "application"], name="unique_agenda_item")]

    def __str__(self) -> str:
        return f"{self.meeting}: {self.application.number}"

    @property
    def is_decided(self) -> bool:
        return self.outcome != self.Outcome.PENDING
