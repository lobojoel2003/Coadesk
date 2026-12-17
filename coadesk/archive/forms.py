from django import forms

from coadesk.guidelines.models import WorkType

from .models import ArchiveRecord


class ArchiveSearchForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search decisions",
        widget=forms.SearchInput(attrs={"placeholder": "e.g. vinyl windows, slate roof, 14 Mill Street"}),
    )
    work_type = forms.ModelChoiceField(
        queryset=WorkType.objects.all(), required=False, empty_label="Any kind of work"
    )
    outcome = forms.ChoiceField(choices=[("", "Any outcome"), *ArchiveRecord.Outcome.choices], required=False)
    year = forms.IntegerField(required=False, min_value=1900, max_value=2100)
