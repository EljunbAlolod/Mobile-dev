from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.validators import MinLengthValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from catalog.models import DocumentRequirement, DocumentType

from .constants import MAX_ATTACHMENT_SIZE
from .storage import private_media_storage


def attachment_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"request-attachments/{instance.request_id}/{uuid4().hex}{extension}"


class RequestCounter(models.Model):
    year = models.PositiveSmallIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("year",)

    def __str__(self):
        return f"{self.year}: {self.last_number}"


class DocumentRequest(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_VERIFICATION = "UNDER_VERIFICATION", "Under Verification"
        FOR_PROCESSING = "FOR_PROCESSING", "For Processing"
        READY_FOR_RELEASE = "READY_FOR_RELEASE", "Ready for Release"
        RELEASED = "RELEASED", "Released"
        REJECTED = "REJECTED", "Rejected"

    request_number = models.CharField(max_length=14, unique=True, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="document_requests",
    )
    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.PROTECT,
        related_name="requests",
    )
    copies = models.PositiveSmallIntegerField(validators=(MinValueValidator(1),))
    purpose = models.CharField(max_length=255, validators=(MinLengthValidator(3),))
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_document_requests",
        null=True,
        blank=True,
        limit_choices_to={"role": "RECORDS"},
    )
    submitted_at = models.DateTimeField(default=timezone.now, editable=False)
    verification_started_at = models.DateTimeField(null=True, blank=True)
    verification_completed_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    release_instructions = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-submitted_at", "-id")
        indexes = [
            models.Index(fields=("status",), name="docreq_status_idx"),
            models.Index(
                fields=("student", "-submitted_at"),
                name="docreq_student_time_idx",
            ),
            models.Index(
                fields=("assigned_to", "status"),
                name="docreq_assignee_status_idx",
            ),
            models.Index(
                fields=("submitted_at", "document_type"),
                name="docreq_submitted_type_idx",
            ),
            models.Index(
                fields=("released_at", "document_type"),
                name="docreq_released_type_idx",
                condition=models.Q(status="RELEASED"),
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(copies__gte=1),
                name="docreq_copies_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=(
                        "SUBMITTED",
                        "UNDER_VERIFICATION",
                        "FOR_PROCESSING",
                        "READY_FOR_RELEASE",
                        "RELEASED",
                        "REJECTED",
                    )
                ),
                name="docreq_valid_status",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="RELEASED")
                | models.Q(released_at__isnull=False),
                name="docreq_released_has_time",
            ),
        ]

    def __str__(self):
        return self.request_number


class RequestEvent(models.Model):
    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        ASSIGNED = "ASSIGNED", "Assigned"
        STATUS_CHANGED = "STATUS_CHANGED", "Status Changed"
        RELEASE_RECORDED = "RELEASE_RECORDED", "Release Recorded"

    request = models.ForeignKey(
        DocumentRequest,
        on_delete=models.CASCADE,
        related_name="events",
    )
    event_type = models.CharField(max_length=24, choices=EventType.choices)
    from_status = models.CharField(
        max_length=24,
        choices=DocumentRequest.Status.choices,
        blank=True,
    )
    to_status = models.CharField(
        max_length=24,
        choices=DocumentRequest.Status.choices,
        blank=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="request_events",
        null=True,
        blank=True,
    )
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def __str__(self):
        return f"{self.request.request_number} - {self.event_type}"


class RequestAttachment(models.Model):
    request = models.ForeignKey(
        DocumentRequest,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    requirement = models.ForeignKey(
        DocumentRequirement,
        on_delete=models.PROTECT,
        related_name="request_attachments",
        null=True,
        blank=True,
    )
    file = models.FileField(
        storage=private_media_storage,
        upload_to=attachment_upload_to,
        max_length=255,
    )
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("uploaded_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(size__gte=1, size__lte=MAX_ATTACHMENT_SIZE),
                name="request_attachment_valid_size",
            )
        ]

    def __str__(self):
        return f"{self.request.request_number} - {self.original_name}"


class ReleaseRecord(models.Model):
    request = models.OneToOneField(
        DocumentRequest,
        on_delete=models.PROTECT,
        related_name="release_record",
    )
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="released_document_requests",
    )
    released_at = models.DateTimeField()
    recipient_name = models.CharField(max_length=150)
    delivery_method = models.CharField(max_length=150)

    class Meta:
        ordering = ("-released_at",)

    def __str__(self):
        return f"Release {self.request.request_number}"
