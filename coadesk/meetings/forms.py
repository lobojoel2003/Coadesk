from __future__ import annotations

from django import forms

from .models import AgendaItem, Meeting


class MeetingForm(forms.ModelForm):
    class Meta:
        model = Meeting
        fields = ["starts_at", "location", "status", "members_present", "members_absent", "notes"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "members_present": forms.Textarea(attrs={"rows": 4}),
            "members_absent": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"starts_at": "Date and time"}


class AgendaOutcomeForm(forms.ModelForm):
    outcome = forms.ChoiceField(
        choices=[("", "Choose the outcome"), *(c for c in AgendaItem.Outcome.choices if c[0] != "pending")]
    )

    class Meta:
        model = AgendaItem
        fields = [
            "outcome",
            "motion",
            "moved_by",
            "seconded_by",
            "votes_for",
            "votes_against",
            "abstentions",
            "conditions",
            "discussion",
        ]
        widgets = {
            "motion": forms.Textarea(attrs={"rows": 2}),
            "conditions": forms.Textarea(attrs={"rows": 3}),
            "discussion": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {"conditions": "One per line. Required when approving with conditions."}

    def clean(self):
        data = super().clean()
        outcome = data.get("outcome")
        if (
            outcome == AgendaItem.Outcome.APPROVED_WITH_CONDITIONS
            and not (data.get("conditions") or "").strip()
        ):
            self.add_error("conditions", "List the conditions of approval.")
        if outcome in AgendaItem.FINAL_DECISIONS:
            votes_for = data.get("votes_for") or 0
            votes_against = data.get("votes_against") or 0
            approving = outcome != AgendaItem.Outcome.DENIED
            if approving and votes_for <= votes_against:
                self.add_error("votes_for", "An approval needs more votes for than against.")
        return data


class MinutesForm(forms.ModelForm):
    class Meta:
        model = Meeting
        fields = ["minutes", "minutes_approved"]
        widgets = {"minutes": forms.Textarea(attrs={"rows": 24, "class": "mono"})}
        labels = {"minutes_approved": "Minutes approved by the commission (publish them)"}
