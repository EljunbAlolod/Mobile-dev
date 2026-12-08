from dataclasses import dataclass
from functools import wraps

from django.contrib.auth.views import LoginView, LogoutView, redirect_to_login
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_http_methods

from accounts.models import User
from docrequests import services
from docrequests.exceptions import InvalidTransitionError
from docrequests.models import DocumentRequest
from docrequests.queries import can_view_staff_detail, get_staff_detail, staff_queue
from reports.services import (
    PENDING_STATUSES,
    get_average_turnaround_hours,
    get_queue_report,
    get_completion_report,
    get_turnaround_report,
    get_volume_report,
)

from . import forms


LOGIN_URL = reverse_lazy("webconsole:login")
DASHBOARD_URL = reverse_lazy("webconsole:dashboard")
Status = DocumentRequest.Status


def staff_required(view=None):
    def decorate(view):
        @never_cache
        @wraps(view)
        def protected(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), LOGIN_URL)
            if not forms.can_use_console(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return protected

    return decorate(view) if view is not None else decorate


class ConsoleLoginView(LoginView):
    template_name = "webconsole/login.html"
    authentication_form = forms.ConsoleAuthenticationForm
    next_page = DASHBOARD_URL

class ConsoleLogoutView(LogoutView):
    next_page = LOGIN_URL


@staff_required
@require_safe
def dashboard(request):
    report = get_queue_report()
    oldest_pending = (
        DocumentRequest.objects.filter(status__in=PENDING_STATUSES)
        .select_related("document_type", "assigned_to")
        .order_by("submitted_at", "pk")[:5]
    )
    return render(request, "webconsole/dashboard.html", {
        "status_counts": [(label, report["status_counts"][value]) for value, label in Status.choices],
        "pending_count": report["pending_count"],
        "total_count": report["total_count"],
        "assigned_count": DocumentRequest.objects.filter(assigned_to=request.user).count(),
        "average_hours": get_average_turnaround_hours(),
        "oldest_pending": [(item, can_view_staff_detail(item, request.user)) for item in oldest_pending],
    })


@staff_required
@require_safe
def queue(request):
    form = forms.QueueFilterForm(request.GET)
    if not form.is_valid():
        return render(request, "webconsole/queue.html", {"form": form}, status=400)
    page = Paginator(staff_queue(actor=request.user, filters=form.cleaned_data), 20).get_page(request.GET.get("page"))
    rows = [(item, can_view_staff_detail(item, request.user)) for item in page]
    return render(request, "webconsole/queue.html", {"form": form, "page": page, "rows": rows})


@dataclass(frozen=True)
class WorkflowAction:
    label: str
    form: type
    handler: object
    expected: str
    target: str


WORKFLOW_ACTIONS = {
    "start-verification": WorkflowAction("Start verification", forms.StartVerificationForm, services.start_verification, Status.SUBMITTED, Status.UNDER_VERIFICATION),
    "confirm-complete": WorkflowAction("Confirm completeness", forms.ConfirmCompleteForm, services.confirm_complete, Status.UNDER_VERIFICATION, Status.FOR_PROCESSING),
    "reject": WorkflowAction("Reject request", forms.RejectForm, services.reject_request, Status.UNDER_VERIFICATION, Status.REJECTED),
    "mark-ready": WorkflowAction("Mark ready for release", forms.MarkReadyForm, services.mark_ready, Status.FOR_PROCESSING, Status.READY_FOR_RELEASE),
    "release": WorkflowAction("Record release", forms.ReleaseForm, services.release_request, Status.READY_FOR_RELEASE, Status.RELEASED),
}


@staff_required
@require_safe
def detail(request, pk):
    item = get_staff_detail(request_id=pk, actor=request.user)
    return render(request, "webconsole/detail.html", {
        "item": item,
        "actions": [(slug, action.label) for slug, action in WORKFLOW_ACTIONS.items() if action.expected == item.status],
        "can_assign": request.user.role == User.Role.ADMIN and item.assigned_to_id is None and item.status not in services.CLOSED_STATUSES,
    })


@staff_required
@require_safe
def attachment(request, pk, attachment_id):
    item = services.get_attachment_for_download(request_id=pk, attachment_id=attachment_id, actor=request.user)
    try:
        stream = item.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Attachment was not found.") from exc
    return FileResponse(stream, as_attachment=True, filename=item.original_name, content_type=item.content_type)


def _action_form_response(request, item, label, form, *, status=200):
    return render(request, "webconsole/action.html", {
        "item": item,
        "label": label,
        "form": form,
        "can_open_detail": can_view_staff_detail(item, request.user),
    }, status=status)


def _run_action(request, item, label, form, handler):
    if request.method != "POST":
        return _action_form_response(request, item, label, form)
    if form.is_valid():
        try:
            handler(request_id=item.pk, actor=request.user, **form.cleaned_data)
        except InvalidTransitionError as exc:
            form.add_error(None, str(exc))
            return _action_form_response(request, item, label, form, status=409)
        except ValidationError as exc:
            if hasattr(exc, "error_dict"):
                for field, errors in exc.error_dict.items():
                    form.add_error(field if field in form.fields else None, errors)
            else:
                form.add_error(None, exc)
        else:
            return redirect("webconsole:detail", pk=item.pk)
    return _action_form_response(request, item, label, form, status=400)


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def workflow_action(request, pk, action_slug):
    action = WORKFLOW_ACTIONS.get(action_slug)
    if action is None:
        raise Http404
    try:
        services.authorize_workflow_action(
            request_id=pk, actor=request.user,
            expected_status=action.expected, target_status=action.target,
        )
    except InvalidTransitionError as exc:
        return render(request, "webconsole/conflict.html", {"message": str(exc)}, status=409)
    item = get_object_or_404(DocumentRequest.objects.select_related("document_type"), pk=pk)
    initial = {"release_instructions": item.document_type.default_release_instructions} if action_slug == "mark-ready" else None
    form = action.form(request.POST if request.method == "POST" else None, initial=initial)
    return _run_action(request, item, action.label, form, action.handler)


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def assignment(request, pk):
    if request.user.role != User.Role.ADMIN:
        raise PermissionDenied
    item = get_object_or_404(DocumentRequest, pk=pk)
    if item.status in services.CLOSED_STATUSES:
        return render(request, "webconsole/conflict.html", {"message": "Closed requests cannot be assigned."}, status=400)
    if item.assigned_to_id is not None:
        return render(request, "webconsole/conflict.html", {"message": "This request has already been assigned."}, status=400)
    form = forms.AssignmentForm(request.POST if request.method == "POST" else None)
    return _run_action(request, item, "Assign request", form, services.assign_document_request)


@staff_required
@require_safe
def reports(request):
    today = timezone.localdate()
    defaults = {"date_from": today.replace(day=1), "date_to": today, "group_by": "day"}
    form = forms.ReportFilterForm(request.GET or defaults)
    if not form.is_valid():
        return render(request, "webconsole/reports.html", {"form": form}, status=400)
    date_range = {"from_date": form.cleaned_data["date_from"], "to_date": form.cleaned_data["date_to"]}
    return render(request, "webconsole/reports.html", {
        "form": form,
        "volume": get_volume_report(**date_range, group_by=form.cleaned_data["group_by"]),
        "turnaround": get_turnaround_report(**date_range),
        "completions": get_completion_report(**date_range),
    })
