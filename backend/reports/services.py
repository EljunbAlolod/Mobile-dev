"""Database-backed report queries for document requests."""

from datetime import datetime, time

from django.db.models import (
    Avg,
    Count,
    ExpressionWrapper,
    F,
    FloatField,
    Q,
    Value,
)
from django.db.models.functions import Extract, TruncDate, TruncDay, TruncMonth, TruncWeek
from django.utils import timezone

from docrequests.models import DocumentRequest


PENDING_STATUSES = (
    DocumentRequest.Status.SUBMITTED,
    DocumentRequest.Status.UNDER_VERIFICATION,
    DocumentRequest.Status.FOR_PROCESSING,
    DocumentRequest.Status.READY_FOR_RELEASE,
)


def _date_bounds(from_date, to_date):
    local_timezone = timezone.get_current_timezone()
    return (
        timezone.make_aware(datetime.combine(from_date, time.min), local_timezone),
        timezone.make_aware(datetime.combine(to_date, time.max), local_timezone),
    )


def _document_type(row):
    return {
        "id": row["document_type_id"],
        "code": row["document_type__code"],
        "name": row["document_type__name"],
    }


def get_queue_report():
    count_expressions = {
        f"count_{status.lower()}": Count("id", filter=Q(status=status))
        for status in DocumentRequest.Status.values
    }
    counts = DocumentRequest.objects.aggregate(
        total_count=Count("id"),
        pending_count=Count("id", filter=Q(status__in=PENDING_STATUSES)),
        **count_expressions,
    )
    return {
        "total_count": counts["total_count"],
        "pending_count": counts["pending_count"],
        "status_counts": {
            status: counts[f"count_{status.lower()}"]
            for status in DocumentRequest.Status.values
        },
    }


def get_volume_report(*, from_date, to_date, group_by):
    start, end = _date_bounds(from_date, to_date)
    truncation = {
        "day": TruncDay,
        "week": TruncWeek,
        "month": TruncMonth,
    }[group_by]
    local_timezone = timezone.get_current_timezone()
    rows = (
        DocumentRequest.objects.filter(submitted_at__gte=start, submitted_at__lte=end)
        .annotate(period=truncation("submitted_at", tzinfo=local_timezone))
        .values(
            "period",
            "document_type_id",
            "document_type__code",
            "document_type__name",
        )
        .annotate(request_count=Count("id"))
        .order_by("period", "document_type__code", "document_type_id")
    )
    groups = [
        {
            "period_start": row["period"].date(),
            "document_type": _document_type(row),
            "request_count": row["request_count"],
        }
        for row in rows
    ]
    return {
        "from": from_date,
        "to": to_date,
        "group_by": group_by,
        "total_count": sum(group["request_count"] for group in groups),
        "groups": groups,
    }


def _turnaround_hours():
    return ExpressionWrapper(
        Extract(F("released_at") - F("submitted_at"), "epoch") / Value(3600.0),
        output_field=FloatField(),
    )


def get_average_turnaround_hours():
    average = DocumentRequest.objects.filter(
        status=DocumentRequest.Status.RELEASED,
    ).aggregate(average=Avg(_turnaround_hours()))["average"]
    return round(average, 2) if average is not None else None


def get_turnaround_report(*, from_date, to_date):
    start, end = _date_bounds(from_date, to_date)
    turnaround_hours = _turnaround_hours()
    rows = (
        DocumentRequest.objects.filter(
            status=DocumentRequest.Status.RELEASED,
            released_at__gte=start,
            released_at__lte=end,
        )
        .values(
            "document_type_id",
            "document_type__code",
            "document_type__name",
        )
        .annotate(
            request_count=Count("id"),
            average_hours=Avg(turnaround_hours),
        )
        .order_by("document_type__code", "document_type_id")
    )
    groups = [
        {
            "document_type": _document_type(row),
            "request_count": row["request_count"],
            "average_hours": round(row["average_hours"], 2),
        }
        for row in rows
    ]
    return {
        "from": from_date,
        "to": to_date,
        "unit": "hours",
        "released_count": sum(group["request_count"] for group in groups),
        "groups": groups,
    }


def get_completion_report(*, from_date, to_date):
    start, end = _date_bounds(from_date, to_date)
    local_timezone = timezone.get_current_timezone()
    rows = (
        DocumentRequest.objects.filter(
            status=DocumentRequest.Status.RELEASED,
            released_at__gte=start,
            released_at__lte=end,
        )
        .annotate(completion_date=TruncDate("released_at", tzinfo=local_timezone))
        .values(
            "completion_date",
            "document_type_id",
            "document_type__code",
            "document_type__name",
        )
        .annotate(completed_count=Count("id"))
        .order_by("completion_date", "document_type__code", "document_type_id")
    )
    groups = [
        {
            "completion_date": row["completion_date"],
            "document_type": _document_type(row),
            "completed_count": row["completed_count"],
        }
        for row in rows
    ]
    return {
        "from": from_date,
        "to": to_date,
        "completed_count": sum(group["completed_count"] for group in groups),
        "groups": groups,
    }
