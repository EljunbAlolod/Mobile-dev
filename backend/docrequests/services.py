"""Transactional business operations for document requests."""

import os
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from accounts.models import User
from catalog.models import DocumentRequirement, DocumentType
from notifications.models import Notification

from .constants import (
    ALLOWED_ATTACHMENT_TYPES,
    MAX_ATTACHMENTS,
    MAX_ATTACHMENT_SIZE,
    MAX_TOTAL_ATTACHMENT_SIZE,
)
from .exceptions import InvalidTransitionError
from .models import (
    DocumentRequest,
    ReleaseRecord,
    RequestAttachment,
    RequestCounter,
    RequestEvent,
)


CLOSED_STATUSES = {
    DocumentRequest.Status.RELEASED,
    DocumentRequest.Status.REJECTED,
}


def _detect_attachment_content_type(content):
    if content.startswith(b"%PDF-") and b"%%EOF" in content[-1024:]:
        return "application/pdf"
    if content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"):
        return "image/jpeg"
    if (
        content.startswith(b"\x89PNG\r\n\x1a\n")
        and content[12:16] == b"IHDR"
        and b"IEND" in content[-12:]
    ):
        return "image/png"
    return None


def _validate_attachment_files(files):
    if len(files) > MAX_ATTACHMENTS:
        raise ValidationError({"files": f"A request may contain at most {MAX_ATTACHMENTS} files."})

    validated_files = []
    total_size = 0
    for position, uploaded_file in enumerate(files, start=1):
        original_name = os.path.basename(uploaded_file.name.replace("\\", "/"))
        extension = Path(original_name).suffix.lower()
        expected_content_type = ALLOWED_ATTACHMENT_TYPES.get(extension)
        if expected_content_type is None:
            raise ValidationError(
                {"files": f"File {position} must be a PDF, JPG, JPEG, or PNG."}
            )
        if not original_name or len(original_name) > 255:
            raise ValidationError(
                {"files": f"File {position} must have a name of at most 255 characters."}
            )
        if uploaded_file.size < 1 or uploaded_file.size > MAX_ATTACHMENT_SIZE:
            raise ValidationError(
                {"files": f"File {position} must be no larger than {MAX_ATTACHMENT_SIZE // (1024 * 1024)} MB."}
            )
        total_size += uploaded_file.size
        if total_size > MAX_TOTAL_ATTACHMENT_SIZE:
            raise ValidationError(
                {"files": f"Files must total no more than {MAX_TOTAL_ATTACHMENT_SIZE // (1024 * 1024)} MB."}
            )

        content = uploaded_file.read()
        uploaded_file.seek(0)
        detected_content_type = _detect_attachment_content_type(content)
        if detected_content_type != expected_content_type:
            raise ValidationError(
                {"files": f"File {position} content does not match its extension."}
            )
        validated_files.append(
            {
                "uploaded_file": uploaded_file,
                "original_name": original_name,
                "content_type": detected_content_type,
                "size": uploaded_file.size,
            }
        )
    return validated_files


def _resolve_attachment_requirements(document_type, requirement_ids):
    requirements = list(
        DocumentRequirement.objects.filter(document_type=document_type).order_by(
            "sort_order", "id"
        )
    )
    requirements_by_id = {requirement.pk: requirement for requirement in requirements}
    resolved = []
    errors = []
    for position, raw_requirement_id in enumerate(requirement_ids, start=1):
        if raw_requirement_id in (None, ""):
            resolved.append(None)
            continue
        try:
            requirement_id = int(raw_requirement_id)
        except (TypeError, ValueError):
            errors.append(f"File {position} has an invalid requirement.")
            resolved.append(None)
            continue
        requirement = requirements_by_id.get(requirement_id)
        if requirement is None:
            errors.append(f"File {position} has a requirement from another document type.")
        resolved.append(requirement)
    if errors:
        raise ValidationError({"file_requirements": errors})

    supplied_requirement_ids = {
        requirement.pk for requirement in resolved if requirement is not None
    }
    missing = [
        requirement.label
        for requirement in requirements
        if requirement.requires_upload and requirement.pk not in supplied_requirement_ids
    ]
    if missing:
        raise ValidationError(
            {"files": [f"Upload required for: {label}." for label in missing]}
        )
    return resolved


def _get_locked_request(request_id):
    try:
        return (
            DocumentRequest.objects.select_for_update(of=("self",))
            .select_related("student", "document_type", "assigned_to")
            .get(pk=request_id)
        )
    except DocumentRequest.DoesNotExist as exc:
        raise Http404("Document request was not found.") from exc


def _ensure_transition(document_request, expected_status, target_status):
    if document_request.status in CLOSED_STATUSES:
        raise InvalidTransitionError("Closed requests cannot be changed.")
    if document_request.status != expected_status:
        raise InvalidTransitionError(
            f"Cannot transition from {document_request.status} to {target_status}."
        )


def _authorize_actor(document_request, actor):
    if not actor.is_active:
        raise PermissionDenied("An active staff account is required.")
    if actor.role == User.Role.ADMIN:
        return False
    if actor.role != User.Role.RECORDS:
        raise PermissionDenied("Records personnel or administrator access is required.")
    if document_request.assigned_to_id != actor.pk:
        raise PermissionDenied("Only the assignee or an administrator can perform this action.")


def authorize_workflow_action(
    *,
    request_id,
    actor,
    expected_status=None,
    target_status=None,
):
    try:
        document_request = DocumentRequest.objects.only("assigned_to", "status").get(
            pk=request_id
        )
    except DocumentRequest.DoesNotExist as exc:
        raise Http404("Document request was not found.") from exc
    _authorize_actor(document_request, actor)
    if expected_status is not None:
        _ensure_transition(document_request, expected_status, target_status)


def _create_notification(*, recipient, document_request, kind, title, body):
    return Notification.objects.create(
        recipient=recipient,
        request=document_request,
        kind=kind,
        title=title,
        body=body,
    )


def _record_transition(
    *,
    document_request,
    actor,
    target_status,
    note="",
    event_type=RequestEvent.EventType.STATUS_CHANGED,
    timestamp_fields=None,
):
    previous_status = document_request.status
    document_request.status = target_status
    update_fields = ["status", "updated_at"]
    for field_name, value in (timestamp_fields or {}).items():
        setattr(document_request, field_name, value)
        update_fields.append(field_name)
    document_request.save(update_fields=update_fields)

    event = RequestEvent.objects.create(
        request=document_request,
        event_type=event_type,
        from_status=previous_status,
        to_status=target_status,
        actor=actor,
        note=note,
    )

    body = (
        f"Request {document_request.request_number} is now "
        f"{document_request.get_status_display()}."
    )
    if target_status == DocumentRequest.Status.READY_FOR_RELEASE:
        body = f"{body} {document_request.release_instructions}"

    _create_notification(
        recipient=document_request.student,
        document_request=document_request,
        kind=Notification.Kind.STATUS_CHANGED,
        title=f"Request {document_request.get_status_display()}",
        body=body,
    )
    return event


def create_document_request(
    *,
    student,
    document_type,
    copies,
    purpose,
    files=(),
    file_requirement_ids=(),
):
    purpose = purpose.strip()
    files = list(files)
    file_requirement_ids = list(file_requirement_ids)
    errors = {}
    if len(files) != len(file_requirement_ids):
        errors["file_requirements"] = "Provide one requirement value for each file."
    if errors:
        raise ValidationError(errors)
    validated_files = _validate_attachment_files(files)
    stored_files = []

    try:
        with transaction.atomic():
            try:
                document_type = DocumentType.objects.select_for_update().get(
                    pk=document_type.pk
                )
            except (DocumentType.DoesNotExist, AttributeError):
                raise ValidationError({"document_type": "Document type was not found."})

            if student.role != User.Role.STUDENT:
                errors["student"] = "Only student users can submit document requests."
            if not document_type.is_active:
                errors["document_type"] = "This document type is not active."
            if copies < 1 or copies > document_type.max_copies:
                errors["copies"] = (
                    f"Copies must be between 1 and {document_type.max_copies}."
                )
            if len(purpose) < 3 or len(purpose) > 255:
                errors["purpose"] = "Purpose must contain between 3 and 255 characters."
            if errors:
                raise ValidationError(errors)

            attachment_requirements = _resolve_attachment_requirements(
                document_type,
                file_requirement_ids,
            )
            submitted_at = timezone.now()
            submission_year = timezone.localtime(submitted_at).year
            counter, _ = RequestCounter.objects.select_for_update().get_or_create(
                year=submission_year,
                defaults={"last_number": 0},
            )
            counter.last_number += 1
            counter.save(update_fields=("last_number",))

            document_request = DocumentRequest(
                request_number=f"DR-{submission_year}-{counter.last_number:06d}",
                student=student,
                document_type=document_type,
                copies=copies,
                purpose=purpose,
                status=DocumentRequest.Status.SUBMITTED,
                submitted_at=submitted_at,
            )
            document_request.full_clean()
            document_request.save()

            for file_data, requirement in zip(
                validated_files,
                attachment_requirements,
                strict=True,
            ):
                attachment = RequestAttachment(
                    request=document_request,
                    requirement=requirement,
                    original_name=file_data["original_name"],
                    content_type=file_data["content_type"],
                    size=file_data["size"],
                )
                file_field = attachment._meta.get_field("file")
                storage = attachment.file.storage
                generated_name = file_field.generate_filename(
                    attachment,
                    file_data["original_name"],
                )
                stored_files.append((storage, generated_name))
                saved_name = storage.save(
                    generated_name,
                    file_data["uploaded_file"],
                    max_length=file_field.max_length,
                )
                attachment.file.name = saved_name
                if saved_name != generated_name:
                    stored_files.append((storage, saved_name))
                attachment.full_clean()
                attachment.save()

            RequestEvent.objects.create(
                request=document_request,
                event_type=RequestEvent.EventType.CREATED,
                to_status=DocumentRequest.Status.SUBMITTED,
                actor=student,
            )
            _create_notification(
                recipient=student,
                document_request=document_request,
                kind=Notification.Kind.STATUS_CHANGED,
                title="Request Submitted",
                body=(
                    f"Request {document_request.request_number} is now "
                    f"{document_request.get_status_display()}."
                ),
            )
        return document_request
    except Exception:
        for storage, name in stored_files:
            try:
                storage.delete(name)
            except Exception:
                pass
        raise


def get_attachment_for_download(*, request_id, attachment_id, actor):
    if not actor.is_active:
        raise PermissionDenied("An active account is required.")
    try:
        attachment = RequestAttachment.objects.select_related("request").get(
            pk=attachment_id,
            request_id=request_id,
        )
    except RequestAttachment.DoesNotExist as exc:
        raise Http404("Attachment was not found.") from exc

    document_request = attachment.request
    if actor.role == User.Role.STUDENT:
        if document_request.student_id != actor.pk:
            raise Http404("Attachment was not found.")
    elif actor.role == User.Role.RECORDS:
        if document_request.assigned_to_id != actor.pk:
            raise PermissionDenied(
                "Only the assignee or an administrator can download this attachment."
            )
    elif actor.role != User.Role.ADMIN:
        raise PermissionDenied("Request access is required.")
    return attachment


@transaction.atomic
def assign_document_request(*, request_id, actor, assignee):
    if not actor.is_active or actor.role != User.Role.ADMIN:
        raise PermissionDenied("An active administrator account is required.")

    document_request = _get_locked_request(request_id)
    if document_request.status in CLOSED_STATUSES:
        raise ValidationError({"request": "Closed requests cannot be assigned."})

    try:
        assignee = User.objects.select_for_update().get(pk=assignee.pk)
    except (User.DoesNotExist, AttributeError):
        raise ValidationError({"assignee_id": "Assignee was not found."})
    if assignee.role != User.Role.RECORDS or not assignee.is_active:
        raise ValidationError(
            {"assignee_id": "Select an active records personnel user."}
        )
    if document_request.assigned_to_id is not None:
        raise ValidationError({"request": "This request has already been assigned."})

    document_request.assigned_to = assignee
    document_request.save(update_fields=("assigned_to", "updated_at"))
    RequestEvent.objects.create(
        request=document_request,
        event_type=RequestEvent.EventType.ASSIGNED,
        from_status=document_request.status,
        to_status=document_request.status,
        actor=actor,
        note="Assigned by administrator.",
    )
    return document_request


@transaction.atomic
def start_verification(*, request_id, actor, note=""):
    document_request = _get_locked_request(request_id)
    _authorize_actor(document_request, actor)
    _ensure_transition(
        document_request,
        DocumentRequest.Status.SUBMITTED,
        DocumentRequest.Status.UNDER_VERIFICATION,
    )
    now = timezone.now()

    _record_transition(
        document_request=document_request,
        actor=actor,
        target_status=DocumentRequest.Status.UNDER_VERIFICATION,
        note=note.strip(),
        timestamp_fields={"verification_started_at": now},
    )
    return document_request


@transaction.atomic
def confirm_complete(*, request_id, actor, completeness_confirmed, note=""):
    document_request = _get_locked_request(request_id)
    _authorize_actor(document_request, actor)
    _ensure_transition(
        document_request,
        DocumentRequest.Status.UNDER_VERIFICATION,
        DocumentRequest.Status.FOR_PROCESSING,
    )
    if completeness_confirmed is not True:
        raise ValidationError(
            {"completeness_confirmed": "Completeness must be confirmed."}
        )

    _record_transition(
        document_request=document_request,
        actor=actor,
        target_status=DocumentRequest.Status.FOR_PROCESSING,
        note=note.strip(),
        timestamp_fields={"verification_completed_at": timezone.now()},
    )
    return document_request


@transaction.atomic
def reject_request(*, request_id, actor):
    document_request = _get_locked_request(request_id)
    _authorize_actor(document_request, actor)
    _ensure_transition(
        document_request,
        DocumentRequest.Status.UNDER_VERIFICATION,
        DocumentRequest.Status.REJECTED,
    )
    _record_transition(
        document_request=document_request,
        actor=actor,
        target_status=DocumentRequest.Status.REJECTED,
    )
    return document_request


@transaction.atomic
def mark_ready(*, request_id, actor, release_instructions):
    document_request = _get_locked_request(request_id)
    _authorize_actor(document_request, actor)
    _ensure_transition(
        document_request,
        DocumentRequest.Status.FOR_PROCESSING,
        DocumentRequest.Status.READY_FOR_RELEASE,
    )
    release_instructions = release_instructions.strip()
    if not release_instructions:
        raise ValidationError(
            {"release_instructions": "Release instructions are required."}
        )

    document_request.release_instructions = release_instructions
    document_request.save(update_fields=("release_instructions", "updated_at"))
    _record_transition(
        document_request=document_request,
        actor=actor,
        target_status=DocumentRequest.Status.READY_FOR_RELEASE,
        note=release_instructions,
        timestamp_fields={"ready_at": timezone.now()},
    )
    return document_request


@transaction.atomic
def release_request(
    *,
    request_id,
    actor,
    recipient_name,
    delivery_method,
):
    document_request = _get_locked_request(request_id)
    _authorize_actor(document_request, actor)
    _ensure_transition(
        document_request,
        DocumentRequest.Status.READY_FOR_RELEASE,
        DocumentRequest.Status.RELEASED,
    )

    recipient_name = recipient_name.strip()
    delivery_method = delivery_method.strip()
    errors = {}
    if not recipient_name:
        errors["recipient_name"] = "Recipient name is required."
    if not delivery_method:
        errors["delivery_method"] = "Delivery method is required."
    if errors:
        raise ValidationError(errors)

    released_at = timezone.now()
    release_record = ReleaseRecord(
        request=document_request,
        released_by=actor,
        released_at=released_at,
        recipient_name=recipient_name,
        delivery_method=delivery_method,
    )
    release_record.full_clean()
    release_record.save()

    _record_transition(
        document_request=document_request,
        actor=actor,
        target_status=DocumentRequest.Status.RELEASED,
        event_type=RequestEvent.EventType.RELEASE_RECORDED,
        timestamp_fields={"released_at": released_at},
    )
    return document_request
