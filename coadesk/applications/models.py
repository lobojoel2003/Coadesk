from __future__ import annotations

import builtins
import uuid
from datetime import date

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from coadesk.core.models import Sequence
from coadesk.guidelines.constants import Action, Elevation, Review
from coadesk.guidelines.work import ProposedWork


class Application(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        IN_REVIEW = "in_review", "In staff review"
        SCHEDULED = "scheduled", "Scheduled for hearing"
        APPROVED = "approved", "Approved"
        DENIED = "denied", "Denied"
        WITHDRAWN = "withdrawn", "Withdrawn"
        NOT_REQUIRED = "not_required", "No certificate required"

    class Role(models.TextChoices):
        OWNER = "owner", "Property owner"
        CONTRACTOR = "contractor", "Contractor"
        ARCHITECT = "architect", "Architect or designer"
        TENANT = "tenant", "Tenant"
        OTHER = "other", "Other agent of the owner"

    class Source(models.TextChoices):
        ONLINE = "online", "Submitted online"
        STAFF = "staff", "Entered by staff"

    OPEN_STATUSES = (Status.SUBMITTED, Status.IN_REVIEW, Status.SCHEDULED)

    number = models.CharField(max_length=20, unique=True, editable=False)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    property = models.ForeignKey("properties.Property", on_delete=models.PROTECT, related_name="applications")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)

    review_track = models.CharField(max_length=20, choices=Review.choices, default=Review.FULL)
    track_reasons = models.JSONField(default=list, blank=True)
    track_overridden = models.BooleanField(default=False)
    track_override_reason = models.TextField(blank=True)

    applicant_name = models.CharField(max_length=200)
    applicant_email = models.EmailField()
    applicant_phone = models.CharField(max_length=40, blank=True)
    applicant_role = models.CharField(max_length=20, choices=Role.choices, default=Role.OWNER)
    owner_consent = models.BooleanField(
        default=False,
        help_text="The applicant confirms the owner has authorised the application.",
    )
    project_summary = models.TextField(
        help_text="A sentence or two on what you want to do and why.",
    )
    contractor = models.CharField(max_length=200, blank=True)
    estimated_start = models.DateField(null=True, blank=True)
    expected_completion = models.DateField(null=True, blank=True)

    source = models.CharField(max_length=20, choices=Source.choices, default=Source.ONLINE)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_applications",
    )
    submitted_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-submitted_at", "-pk"]
        indexes = [models.Index(fields=["status"]), models.Index(fields=["review_track"])]

    def __str__(self) -> str:
        return f"{self.number} {self.property}"

    def save(self, *args, **kwargs):
        if not self.number:
            year = timezone.localdate(self.submitted_at).year
            self.number = f"{year}-{Sequence.next_value(f'application-{year}'):03d}"
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("applications:detail", args=[self.number])

    def get_tracking_url(self) -> str:
        return reverse("applications:track", args=[self.token])

    @builtins.property  # the "property" field shadows the builtin here
    def is_open(self) -> bool:
        return self.status in self.OPEN_STATUSES

    @builtins.property  # the "property" field shadows the builtin here
    def proposed_work(self) -> list[ProposedWork]:
        return [ProposedWork.from_item(item) for item in self.items.all()]

    @builtins.property  # the "property" field shadows the builtin here
    def status_class(self) -> str:
        return {
            self.Status.APPROVED: "approved",
            self.Status.DENIED: "denied",
            self.Status.WITHDRAWN: "neutral",
            self.Status.NOT_REQUIRED: "neutral",
            self.Status.SCHEDULED: "scheduled",
        }.get(self.status, "open")

    @builtins.property  # the "property" field shadows the builtin here
    def track_class(self) -> str:
        return self.review_track

    @builtins.property  # the "property" field shadows the builtin here
    def work_label(self) -> str:
        labels = [item.label for item in self.items.all()]
        if not labels:
            return self.project_summary[:80]
        text = labels[0].capitalize()
        if len(labels) > 1:
            text += f" and {len(labels) - 1} more"
        return text

    @builtins.property  # the "property" field shadows the builtin here
    def days_open(self) -> int:
        end = timezone.now()
        decision = getattr(self, "decision", None) if self.pk else None
        if decision is not None:
            return max((decision.decided_on - timezone.localdate(self.submitted_at)).days, 0)
        return max((end - self.submitted_at).days, 0)


class WorkItem(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="items")
    work_type = models.ForeignKey("guidelines.WorkType", on_delete=models.PROTECT, related_name="+")
    elevation = models.CharField(max_length=20, choices=Elevation.choices, default=Elevation.FRONT)
    action = models.CharField(max_length=20, choices=Action.choices, default=Action.REPAIR)
    existing_material = models.CharField(max_length=200, blank=True)
    proposed_material = models.CharField(max_length=200, blank=True)
    in_kind = models.BooleanField(
        "in kind",
        default=False,
        help_text="The new work matches the existing in material, design and dimensions.",
    )
    visible_from_street = models.BooleanField(default=True)
    description = models.TextField()
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return self.label

    @property
    def label(self) -> str:
        return ProposedWork.from_item(self).label


def application_photo_path(instance: ApplicationPhoto, filename: str) -> str:
    today = date.today()
    return f"applications/{today:%Y/%m}/{uuid.uuid4().hex[:12]}-{filename[-60:]}"


class ApplicationPhoto(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=application_photo_path)
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self) -> str:
        return self.caption or self.image.name


class GuidelineCitation(models.Model):
    class Source(models.TextChoices):
        STRUCTURE = "structure", "Matched by work type"
        TEXT = "text", "Matched by description"
        LLM = "llm", "Suggested by local model"
        STAFF = "staff", "Added by staff"

    class Finding(models.TextChoices):
        PENDING = "", "Not yet assessed"
        CONSISTENT = "consistent", "Consistent"
        INCONSISTENT = "inconsistent", "Inconsistent"
        NEEDS_INFO = "needs_info", "Needs more information"
        NOT_APPLICABLE = "not_applicable", "Not applicable"

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="citations")
    section = models.ForeignKey(
        "guidelines.GuidelineSection", on_delete=models.CASCADE, related_name="citations"
    )
    score = models.FloatField(default=0)
    reasons = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.STRUCTURE)
    finding = models.CharField(max_length=20, choices=Finding.choices, default=Finding.PENDING, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-score", "section__number"]
        constraints = [
            models.UniqueConstraint(fields=["application", "section"], name="unique_citation_per_application")
        ]

    def __str__(self) -> str:
        return f"{self.application.number} cites {self.section.number}"


class StaffReport(models.Model):
    class Recommendation(models.TextChoices):
        APPROVE = "approve", "Approve"
        APPROVE_WITH_CONDITIONS = "approve_with_conditions", "Approve with conditions"
        DISCUSS = "discuss", "Discuss; possible modification"
        DENY = "deny", "Deny"
        NOT_REQUIRED = "not_required", "No certificate required"

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="report")
    body = models.TextField()
    recommendation = models.CharField(max_length=30, choices=Recommendation.choices)
    suggested_conditions = models.TextField(blank=True)
    generated_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    is_edited = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"Staff report for {self.application.number}"

    @property
    def conditions_list(self) -> list[str]:
        return [c.strip() for c in self.suggested_conditions.splitlines() if c.strip()]


class Decision(models.Model):
    class Outcome(models.TextChoices):
        APPROVED = "approved", "Approved"
        APPROVED_WITH_CONDITIONS = "approved_with_conditions", "Approved with conditions"
        DENIED = "denied", "Denied"
        NOT_REQUIRED = "not_required", "No certificate required"

    class Kind(models.TextChoices):
        ADMINISTRATIVE = "administrative", "Administrative approval"
        COMMISSION = "commission", "Commission vote"

    APPROVALS = (Outcome.APPROVED, Outcome.APPROVED_WITH_CONDITIONS)

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="decision")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    outcome = models.CharField(max_length=30, choices=Outcome.choices)
    decided_on = models.DateField(default=timezone.localdate)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    meeting = models.ForeignKey(
        "meetings.Meeting", null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions"
    )
    motion = models.TextField(blank=True)
    moved_by = models.CharField(max_length=120, blank=True)
    seconded_by = models.CharField(max_length=120, blank=True)
    votes_for = models.PositiveSmallIntegerField(default=0)
    votes_against = models.PositiveSmallIntegerField(default=0)
    abstentions = models.PositiveSmallIntegerField(default=0)
    findings = models.TextField(blank=True, help_text="Why the decision was made.")
    conditions = models.TextField(blank=True, help_text="One condition per line.")
    certificate_number = models.CharField(max_length=30, unique=True, null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-decided_on", "-pk"]

    def __str__(self) -> str:
        return f"{self.application.number}: {self.get_outcome_display()}"

    @property
    def is_approval(self) -> bool:
        return self.outcome in self.APPROVALS

    @property
    def conditions_list(self) -> list[str]:
        return [c.strip() for c in self.conditions.splitlines() if c.strip()]

    @property
    def vote_summary(self) -> str:
        if self.kind != self.Kind.COMMISSION:
            return ""
        text = f"{self.votes_for}–{self.votes_against}"
        if self.abstentions:
            text += f", {self.abstentions} abstaining"
        return text

    @property
    def is_expired(self) -> bool:
        return bool(self.expires_on and self.expires_on < timezone.localdate())

    def get_certificate_url(self) -> str:
        return reverse("applications:certificate", args=[self.application.number])

    def get_verify_url(self) -> str:
        return reverse("applications:verify", args=[self.certificate_number or "none"])


class Inspection(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        PASSED = "passed", "Work matches approval"
        FAILED = "failed", "Work does not match approval"
        WAIVED = "waived", "Waived"

    decision = models.ForeignKey(Decision, on_delete=models.CASCADE, related_name="inspections")
    due_on = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    completed_on = models.DateField(null=True, blank=True)
    inspector = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["due_on", "pk"]

    def __str__(self) -> str:
        return f"Inspection for {self.decision.application.number} due {self.due_on}"

    @property
    def is_open(self) -> bool:
        return self.status == self.Status.SCHEDULED

    @property
    def is_overdue(self) -> bool:
        return self.is_open and self.due_on < timezone.localdate()

    @property
    def days_until_due(self) -> int:
        return (self.due_on - timezone.localdate()).days
