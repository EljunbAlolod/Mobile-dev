from datetime import datetime, time

from django.core.exceptions import PermissionDenied
from django.db.models import Q, prefetch_related_objects
from django.http import Http404
from django.utils import timezone

from accounts.models import User

from .models import DocumentRequest


def staff_queue(*, actor, filters):
    queryset = DocumentRequest.objects.select_related(
        "student", "document_type", "assigned_to",
    ).order_by("-submitted_at", "-id")

    if status_value := filters.get("status"):
        queryset = queryset.filter(status=status_value)
    if filters.get("assigned") == "me":
        queryset = queryset.filter(assigned_to=actor)
    elif filters.get("assigned") == "unassigned":
        queryset = queryset.filter(assigned_to__isnull=True)
    if document_type_id := filters.get("document_type"):
        queryset = queryset.filter(document_type_id=document_type_id)

    local_timezone = timezone.get_current_timezone()
    if submitted_from := filters.get("submitted_from"):
        start = timezone.make_aware(datetime.combine(submitted_from, time.min), local_timezone)
        queryset = queryset.filter(submitted_at__gte=start)
    if submitted_to := filters.get("submitted_to"):
        end = timezone.make_aware(datetime.combine(submitted_to, time.max), local_timezone)
        queryset = queryset.filter(submitted_at__lte=end)

    for term in filters.get("search", "").split():
        queryset = queryset.filter(
            Q(request_number__icontains=term)
            | Q(student__username__icontains=term)
            | Q(student__first_name__icontains=term)
            | Q(student__last_name__icontains=term)
        )
    return queryset


def can_view_staff_detail(document_request, actor):
    return actor.is_active and (
        actor.role == User.Role.ADMIN
        or (actor.role == User.Role.RECORDS and document_request.assigned_to_id == actor.pk)
    )


def get_staff_detail(*, request_id, actor):
    try:
        document_request = DocumentRequest.objects.select_related(
            "student", "document_type", "assigned_to", "release_record__released_by",
        ).get(pk=request_id)
    except DocumentRequest.DoesNotExist as exc:
        raise Http404("Document request was not found.") from exc
    if not can_view_staff_detail(document_request, actor):
        raise PermissionDenied("Only the assignee or an administrator can open this request.")
    prefetch_related_objects([document_request], "attachments__requirement", "events__actor")
    return document_request
