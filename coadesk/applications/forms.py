from __future__ import annotations

from django import forms
from django.conf import settings
from django.utils import timezone

from coadesk.guidelines.constants import Review
from coadesk.guidelines.models import GuidelineSection, WorkType
from coadesk.properties.models import Property

from .models import Application, GuidelineCitation, Inspection, StaffReport, WorkItem


class DateInput(forms.DateInput):
    input_type = "date"


class ApplicationForm(forms.ModelForm):
    property = forms.ModelChoiceField(
        queryset=Property.objects.all(),
        empty_label="Choose a building on the map or from this list",
        widget=forms.Select(attrs={"data-property-select": ""}),
    )

    class Meta:
        model = Application
        fields = [
            "property",
            "project_summary",
            "applicant_name",
            "applicant_email",
            "applicant_phone",
            "applicant_role",
            "owner_consent",
            "contractor",
            "estimated_start",
            "expected_completion",
        ]
        labels = {
            "project_summary": "What do you want to do?",
            "applicant_name": "Your name",
            "applicant_email": "Email",
            "applicant_phone": "Phone (optional)",
            "applicant_role": "You are the",
            "owner_consent": "The property owner has authorised this application",
            "contractor": "Contractor (if known)",
            "estimated_start": "Planned start",
            "expected_completion": "Expected completion",
        }
        widgets = {
            "project_summary": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "e.g. Replace the rotted windows on the side elevation with new wood windows that match.",
                }
            ),
            "estimated_start": DateInput(),
            "expected_completion": DateInput(),
        }

    def clean(self):
        data = super().clean()
        role = data.get("applicant_role")
        if role and role != Application.Role.OWNER and not data.get("owner_consent"):
            self.add_error("owner_consent", "Confirm the owner has authorised you to apply.")
        start, end = data.get("estimated_start"), data.get("expected_completion")
        if start and end and end < start:
            self.add_error("expected_completion", "Completion cannot be before the start.")
        return data


class WorkItemForm(forms.ModelForm):
    work_type = forms.ModelChoiceField(queryset=WorkType.objects.all(), empty_label="Choose the kind of work")

    class Meta:
        model = WorkItem
        fields = [
            "work_type",
            "action",
            "elevation",
            "existing_material",
            "proposed_material",
            "in_kind",
            "visible_from_street",
            "description",
        ]
        labels = {
            "action": "What will you do?",
            "elevation": "Where on the building?",
            "existing_material": "Existing material",
            "proposed_material": "Proposed material",
            "in_kind": "Same material, design and size as what is there now (in kind)",
            "visible_from_street": "Visible from a public street",
            "description": "Describe this part of the work",
        }
        widgets = {
            "existing_material": forms.TextInput(attrs={"placeholder": "e.g. wood, 2-over-2 sash"}),
            "proposed_material": forms.TextInput(attrs={"placeholder": "e.g. wood, 2-over-2 sash"}),
            "description": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Size, quantity, location and any details."}
            ),
        }


WorkItemFormSet = forms.formset_factory(
    WorkItemForm, extra=0, min_num=1, validate_min=True, max_num=10, validate_max=True
)


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*", "multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, list | tuple):
            files = [single(item, initial) for item in data if item]
        else:
            files = [single(data, initial)] if data else []
        files = [f for f in files if f]
        limit = settings.COADESK_MAX_PHOTOS
        if len(files) > limit:
            raise forms.ValidationError(f"Upload at most {limit} photos.")
        max_bytes = settings.COADESK_MAX_PHOTO_MB * 1024 * 1024
        for upload in files:
            if upload.size > max_bytes:
                raise forms.ValidationError(
                    f"{upload.name} is larger than {settings.COADESK_MAX_PHOTO_MB} MB."
                )
        return files


class PhotoForm(forms.Form):
    photos = MultipleImageField(
        required=False,
        label="Photos of the building and the area of work",
        help_text="Current conditions help staff decide quickly. JPEG or PNG.",
    )


# ---------------------------------------------------------------------------
# Staff forms
# ---------------------------------------------------------------------------
class TrackOverrideForm(forms.Form):
    review_track = forms.ChoiceField(choices=Review.choices, label="Review track")
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), label="Reason")


class ReportForm(forms.ModelForm):
    class Meta:
        model = StaffReport
        fields = ["recommendation", "suggested_conditions", "body"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 24, "class": "mono"}),
            "suggested_conditions": forms.Textarea(attrs={"rows": 4}),
        }
        help_texts = {
            "body": "Use ## for headings, - for bullets, > for quotes and **bold**.",
            "suggested_conditions": "One condition per line.",
        }


class AddCitationForm(forms.Form):
    section = forms.ModelChoiceField(queryset=GuidelineSection.objects.select_related("chapter"))
    note = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))


class CitationFindingForm(forms.ModelForm):
    class Meta:
        model = GuidelineCitation
        fields = ["finding", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}


class AdministrativeApprovalForm(forms.Form):
    conditions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="One per line. Leave empty for an approval without conditions.",
    )
    findings = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Findings",
        help_text="Why the work meets the guidelines.",
    )


class ScheduleForm(forms.Form):
    meeting = forms.ModelChoiceField(queryset=None, empty_label=None)

    def __init__(self, *args, **kwargs):
        from coadesk.meetings.models import Meeting

        super().__init__(*args, **kwargs)
        self.fields["meeting"].queryset = Meeting.objects.filter(
            status=Meeting.Status.SCHEDULED, starts_at__gte=timezone.now()
        ).order_by("starts_at")


class InspectionForm(forms.ModelForm):
    class Meta:
        model = Inspection
        fields = ["status", "due_on", "completed_on", "inspector", "notes"]
        widgets = {
            "due_on": DateInput(),
            "completed_on": DateInput(),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def clean(self):
        data = super().clean()
        if data.get("status") in {Inspection.Status.PASSED, Inspection.Status.FAILED} and not data.get(
            "completed_on"
        ):
            data["completed_on"] = timezone.localdate()
        return data
