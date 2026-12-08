from django import forms
from django.contrib.auth.forms import AuthenticationForm

from accounts.models import User
from catalog.models import DocumentType
from docrequests.models import DocumentRequest, ReleaseRecord


def can_use_console(user):
    return user.is_authenticated and user.is_active and user.role in {
        User.Role.RECORDS, User.Role.ADMIN,
    }


class BootstrapFields:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                css_class = "form-select"
            elif isinstance(field.widget, forms.CheckboxInput):
                css_class = "form-check-input"
            else:
                css_class = "form-control"
            field.widget.attrs["class"] = css_class


class ConsoleAuthenticationForm(BootstrapFields, AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not can_use_console(user):
            raise self.get_invalid_login_error()


class ConsoleForm(BootstrapFields, forms.Form):
    pass


def date_input():
    return forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})


class QueueFilterForm(ConsoleForm):
    search = forms.CharField(required=False, max_length=150, label="Request number or student")
    status = forms.ChoiceField(required=False, choices=[("", "All statuses"), *DocumentRequest.Status.choices])
    assigned = forms.ChoiceField(required=False, choices=[("", "All assignments"), ("me", "Assigned to me"), ("unassigned", "Unassigned")])
    document_type = forms.ModelChoiceField(required=False, queryset=DocumentType.objects.all(), empty_label="All document types")
    submitted_from = forms.DateField(required=False, widget=date_input())
    submitted_to = forms.DateField(required=False, widget=date_input())

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("submitted_from"), cleaned.get("submitted_to")
        if start and end and start > end:
            self.add_error("submitted_to", "End date must be on or after the start date.")
        if document_type := cleaned.get("document_type"):
            cleaned["document_type"] = document_type.pk
        return cleaned


class ReportFilterForm(ConsoleForm):
    date_from = forms.DateField(label="From", widget=date_input())
    date_to = forms.DateField(label="To", widget=date_input())
    group_by = forms.ChoiceField(choices=[("day", "Day"), ("week", "Week"), ("month", "Month")])

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("date_from"), cleaned.get("date_to")
        if start and end and start > end:
            self.add_error("date_to", "End date must be on or after the start date.")
        return cleaned


class StartVerificationForm(ConsoleForm):
    note = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))


class ConfirmCompleteForm(StartVerificationForm):
    field_order = ("completeness_confirmed", "note")
    completeness_confirmed = forms.BooleanField(label="I confirm the requirements are complete")


class RejectForm(ConsoleForm):
    pass


class MarkReadyForm(ConsoleForm):
    release_instructions = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))


class ReleaseForm(ConsoleForm):
    recipient_name = forms.CharField(max_length=150)
    delivery_method = forms.CharField(max_length=150)


class AssignmentForm(ConsoleForm):
    assignee_id = forms.ModelChoiceField(
        label="Records personnel",
        queryset=User.objects.filter(role=User.Role.RECORDS, is_active=True).order_by("username"),
    )

    def clean(self):
        cleaned = super().clean()
        if "assignee_id" in cleaned:
            cleaned["assignee"] = cleaned.pop("assignee_id")
        return cleaned
