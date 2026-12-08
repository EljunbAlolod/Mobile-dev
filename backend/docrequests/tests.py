from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile, User
from catalog.models import DocumentType
from notifications.models import Notification

from .admin import (
    DocumentRequestAdmin,
    ReleaseRecordAdmin,
    RequestCounterAdmin,
    RequestEventAdmin,
)
from .exceptions import InvalidTransitionError
from .models import DocumentRequest, ReleaseRecord, RequestCounter, RequestEvent
from .services import (
    confirm_complete,
    create_document_request,
    mark_ready,
    reject_request,
    release_request,
    start_verification,
)


def create_student(username):
    student = User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        role=User.Role.STUDENT,
    )
    StudentProfile.objects.create(
        user=student,
        student_number=username,
        program="BS Information Technology",
        year_level="4",
    )
    return student


def get_document_type(code, name):
    document_type, _ = DocumentType.objects.get_or_create(
        code=code,
        defaults={
            "name": name,
            "guidelines": "Test guidelines",
            "max_copies": 5,
            "is_active": True,
        },
    )
    document_type.requirements.update(requires_upload=False)
    return document_type


def create_staff(username, role=User.Role.RECORDS):
    return User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        role=role,
    )


class DocumentRequestApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-REQUEST-1")
        cls.other_student = create_student("2026-REQUEST-2")
        cls.records_user = User.objects.create_user(
            username="request.records",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
        )
        cls.document_type = get_document_type("COG", "Certificate of Grades")
        cls.other_document_type = get_document_type("COE", "Certificate of Enrollment")

    def payload(self, **overrides):
        data = {
            "document_type": self.document_type.pk,
            "copies": 1,
            "purpose": "Scholarship application",
        }
        data.update(overrides)
        return data

    def test_student_submits_request_with_server_number_timestamp_and_event(self):
        self.client.force_authenticate(self.student)
        before = timezone.now()

        response = self.client.post(
            "/api/v1/requests/",
            self.payload(),
            format="multipart",
        )

        after = timezone.now()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertRegex(response.data["request_number"], r"^DR-\d{4}-\d{6}$")
        self.assertEqual(response.data["status"], DocumentRequest.Status.SUBMITTED)

        document_request = DocumentRequest.objects.get(pk=response.data["id"])
        self.assertGreaterEqual(document_request.submitted_at, before)
        self.assertLessEqual(document_request.submitted_at, after)
        self.assertEqual(document_request.student, self.student)
        self.assertEqual(document_request.purpose, "Scholarship application")

        event = document_request.events.get()
        self.assertEqual(event.event_type, RequestEvent.EventType.CREATED)
        self.assertEqual(event.from_status, "")
        self.assertEqual(event.to_status, DocumentRequest.Status.SUBMITTED)
        self.assertEqual(event.actor, self.student)
        self.assertEqual(response.data["timeline"][0]["actor"], "Records Office")

    def test_copies_outside_document_limit_save_nothing(self):
        self.client.force_authenticate(self.student)

        for copies in (0, self.document_type.max_copies + 1):
            with self.subTest(copies=copies):
                response = self.client.post(
                    "/api/v1/requests/",
                    self.payload(copies=copies),
                    format="multipart",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("copies", response.data["error"]["details"])

        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

    def test_invalid_purpose_save_nothing(self):
        self.client.force_authenticate(self.student)

        for purpose in ("", "  ", "ab", "x" * 256):
            with self.subTest(purpose_length=len(purpose)):
                response = self.client.post(
                    "/api/v1/requests/",
                    self.payload(purpose=purpose),
                    format="multipart",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("purpose", response.data["error"]["details"])

        self.assertFalse(DocumentRequest.objects.exists())

    def test_inactive_document_type_cannot_be_requested(self):
        self.document_type.is_active = False
        self.document_type.save(update_fields=("is_active",))
        self.client.force_authenticate(self.student)

        response = self.client.post(
            "/api/v1/requests/",
            self.payload(),
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("document_type", response.data["error"]["details"])
        self.assertFalse(DocumentRequest.objects.exists())

    def test_unexpected_or_server_controlled_fields_are_rejected(self):
        self.client.force_authenticate(self.student)

        response = self.client.post(
            "/api/v1/requests/",
            self.payload(status=DocumentRequest.Status.RELEASED),
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data["error"]["details"])

    def test_request_endpoints_require_student_role(self):
        for user in (None, self.records_user):
            with self.subTest(user=getattr(user, "role", "anonymous")):
                self.client.force_authenticate(user)
                list_response = self.client.get("/api/v1/requests/")
                create_response = self.client.post(
                    "/api/v1/requests/",
                    self.payload(),
                    format="multipart",
                )
                expected = (
                    status.HTTP_401_UNAUTHORIZED
                    if user is None
                    else status.HTTP_403_FORBIDDEN
                )
                self.assertEqual(list_response.status_code, expected)
                self.assertEqual(create_response.status_code, expected)

    def test_list_is_own_newest_first_and_filterable(self):
        oldest = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="First request",
        )
        newest = create_document_request(
            student=self.student,
            document_type=self.other_document_type,
            copies=1,
            purpose="Second request",
        )
        create_document_request(
            student=self.other_student,
            document_type=self.document_type,
            copies=1,
            purpose="Other student request",
        )
        DocumentRequest.objects.filter(pk=oldest.pk).update(
            status=DocumentRequest.Status.UNDER_VERIFICATION,
            verification_started_at=timezone.now(),
        )
        self.client.force_authenticate(self.student)

        response = self.client.get("/api/v1/requests/")
        status_response = self.client.get(
            "/api/v1/requests/",
            {"status": DocumentRequest.Status.UNDER_VERIFICATION},
        )
        type_response = self.client.get(
            "/api/v1/requests/",
            {"document_type": self.other_document_type.pk},
        )

        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [newest.pk, oldest.pk],
        )
        self.assertEqual(status_response.data["count"], 1)
        self.assertEqual(status_response.data["results"][0]["id"], oldest.pk)
        self.assertEqual(type_response.data["count"], 1)
        self.assertEqual(type_response.data["results"][0]["id"], newest.pk)

    def test_student_receives_404_for_another_students_request(self):
        other_request = create_document_request(
            student=self.other_student,
            document_type=self.document_type,
            copies=1,
            purpose="Private request",
        )
        self.client.force_authenticate(self.student)

        response = self.client.get(f"/api/v1/requests/{other_request.pk}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"]["code"], "not_found")

    def test_own_detail_succeeds_and_other_roles_are_denied(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Own request",
        )
        path = f"/api/v1/requests/{document_request.pk}/"

        self.client.force_authenticate(self.student)
        own_response = self.client.get(path)
        self.client.force_authenticate(self.records_user)
        staff_response = self.client.get(path)
        self.client.force_authenticate(None)
        anonymous_response = self.client.get(path)

        self.assertEqual(own_response.status_code, status.HTTP_200_OK)
        self.assertEqual(own_response.data["id"], document_request.pk)
        self.assertEqual(staff_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(anonymous_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_filters_return_validation_errors(self):
        self.client.force_authenticate(self.student)

        status_response = self.client.get("/api/v1/requests/", {"status": "INVALID"})
        type_response = self.client.get("/api/v1/requests/", {"document_type": "abc"})

        self.assertEqual(status_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", status_response.data["error"]["details"])
        self.assertEqual(type_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("document_type", type_response.data["error"]["details"])

    def test_request_list_paginates_at_twenty_items(self):
        for number in range(21):
            create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose=f"Paginated request {number}",
            )
        self.client.force_authenticate(self.student)

        first_page = self.client.get("/api/v1/requests/")
        second_page = self.client.get("/api/v1/requests/", {"page": 2})

        self.assertEqual(first_page.data["count"], 21)
        self.assertEqual(len(first_page.data["results"]), 20)
        self.assertEqual(len(second_page.data["results"]), 1)

    def test_submitted_request_cannot_be_edited_or_deleted(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Immutable request",
        )
        self.client.force_authenticate(self.student)
        path = f"/api/v1/requests/{document_request.pk}/"

        patch_response = self.client.patch(path, {"purpose": "Changed"}, format="json")
        put_response = self.client.put(path, self.payload(purpose="Changed"), format="json")
        delete_response = self.client.delete(path)

        self.assertEqual(patch_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(patch_response.data["error"]["code"], "forbidden")
        self.assertEqual(put_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(put_response.data["error"]["code"], "forbidden")
        self.assertEqual(delete_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(delete_response.data["error"]["code"], "forbidden")
        document_request.refresh_from_db()
        self.assertEqual(document_request.purpose, "Immutable request")


class DocumentRequestServiceAndModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-SERVICE")
        cls.records_user = User.objects.create_user(
            username="service.records",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
        )
        cls.document_type = get_document_type("COG", "Certificate of Grades")

    def test_yearly_sequence_restarts(self):
        with patch("docrequests.services.timezone.now") as mocked_now:
            mocked_now.return_value = timezone.make_aware(datetime(2025, 12, 31, 12, 0))
            first = create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="First year",
            )
            mocked_now.return_value = timezone.make_aware(datetime(2026, 1, 1, 12, 0))
            second = create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="Second year",
            )

        self.assertEqual(first.request_number, "DR-2025-000001")
        self.assertEqual(second.request_number, "DR-2026-000001")

    def test_new_year_uses_manila_date_not_utc_date(self):
        utc_new_year_in_manila = datetime(
            2025,
            12,
            31,
            16,
            30,
            tzinfo=datetime_timezone.utc,
        )
        with patch("docrequests.services.timezone.now", return_value=utc_new_year_in_manila):
            document_request = create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="New year request",
            )

        self.assertEqual(document_request.request_number, "DR-2026-000001")

    def test_service_reloads_and_locks_document_type_rules(self):
        stale_document_type = DocumentType.objects.get(pk=self.document_type.pk)
        DocumentType.objects.filter(pk=self.document_type.pk).update(is_active=False)

        with self.assertRaises(ValidationError):
            create_document_request(
                student=self.student,
                document_type=stale_document_type,
                copies=1,
                purpose="Inactive stale request",
            )

        DocumentType.objects.filter(pk=self.document_type.pk).update(
            is_active=True,
            max_copies=1,
        )
        with self.assertRaises(ValidationError):
            create_document_request(
                student=self.student,
                document_type=stale_document_type,
                copies=2,
                purpose="Stale copy limit",
            )
        self.assertFalse(DocumentRequest.objects.exists())

    def test_service_rejects_non_student_actor(self):
        with self.assertRaises(ValidationError):
            create_document_request(
                student=self.records_user,
                document_type=self.document_type,
                copies=1,
                purpose="Not allowed",
            )
        self.assertFalse(DocumentRequest.objects.exists())

    def test_event_failure_rolls_back_request_and_counter(self):
        with (
            patch(
                "docrequests.services.RequestEvent.objects.create",
                side_effect=RuntimeError("event write failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="Atomic request",
            )

        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

    def test_database_constraints_reject_invalid_values(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DocumentRequest.objects.create(
                request_number="DR-2026-999999",
                student=self.student,
                document_type=self.document_type,
                copies=0,
                purpose="Invalid",
            )

    def test_request_workflow_admin_is_read_only(self):
        for model, admin_class in (
            (DocumentRequest, DocumentRequestAdmin),
            (RequestEvent, RequestEventAdmin),
            (RequestCounter, RequestCounterAdmin),
            (ReleaseRecord, ReleaseRecordAdmin),
        ):
            model_admin = admin_class(model, admin.site)
            with self.subTest(model=model.__name__):
                self.assertFalse(model_admin.has_add_permission(None))
                self.assertFalse(model_admin.has_delete_permission(None))
                self.assertFalse(model_admin.has_change_permission(None))
                self.assertEqual(
                    set(model_admin.get_readonly_fields(None)),
                    {field.name for field in model._meta.fields},
                )


class WorkflowApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-WORKFLOW")
        cls.records_user = create_staff("workflow.records")
        cls.other_records_user = create_staff("workflow.other")
        cls.admin_user = create_staff("workflow.admin", User.Role.ADMIN)
        cls.document_type = get_document_type("WF-CODE", "Workflow Document")

    def create_request(self, *, assigned_to=None):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Workflow test",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=assigned_to or self.records_user
        )
        document_request.refresh_from_db()
        return document_request

    def action(self, document_request, action, data=None, user=None):
        self.client.force_authenticate(user or self.records_user)
        return self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/{action}/",
            data or {},
            format="json",
        )

    def advance_to_ready(self, document_request, user=None):
        actor = user or self.records_user
        self.action(document_request, "start-verification", user=actor)
        self.action(
            document_request,
            "confirm-complete",
            {"completeness_confirmed": True, "note": "Complete."},
            actor,
        )
        self.action(
            document_request,
            "mark-ready",
            {"release_instructions": "Claim at the Records Office."},
            actor,
        )
        document_request.refresh_from_db()
        return document_request

    def test_full_workflow_records_atomic_outputs_for_initial_assignee(self):
        document_request = self.create_request()

        start_response = self.action(
            document_request,
            "start-verification",
            {"note": "Review started."},
        )
        complete_response = self.action(
            document_request,
            "confirm-complete",
            {"completeness_confirmed": True, "note": "Requirements complete."},
        )
        ready_response = self.action(
            document_request,
            "mark-ready",
            {"release_instructions": "Claim at the Records Office counter."},
        )
        release_response = self.action(
            document_request,
            "release",
            {
                "recipient_name": "Test Student",
                "delivery_method": "Records Office pickup",
            },
        )

        self.assertEqual(start_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            start_response.data["status"],
            DocumentRequest.Status.UNDER_VERIFICATION,
        )
        self.assertEqual(start_response.data["assigned_to"]["id"], self.records_user.pk)
        self.assertIsNotNone(start_response.data["verification_started_at"])
        self.assertEqual(
            complete_response.data["status"],
            DocumentRequest.Status.FOR_PROCESSING,
        )
        self.assertIsNotNone(complete_response.data["verification_completed_at"])
        self.assertEqual(
            ready_response.data["status"],
            DocumentRequest.Status.READY_FOR_RELEASE,
        )
        self.assertIsNotNone(ready_response.data["ready_at"])
        self.assertEqual(
            release_response.data["status"],
            DocumentRequest.Status.RELEASED,
        )
        self.assertIsNotNone(release_response.data["released_at"])
        self.assertEqual(
            release_response.data["release_record"]["recipient_name"],
            "Test Student",
        )

        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.RELEASED)
        self.assertEqual(document_request.assigned_to, self.records_user)
        self.assertTrue(hasattr(document_request, "release_record"))
        self.assertEqual(document_request.events.count(), 5)
        self.assertEqual(
            document_request.events.last().event_type,
            RequestEvent.EventType.RELEASE_RECORDED,
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student,
                request=document_request,
                kind=Notification.Kind.STATUS_CHANGED,
            ).count(),
            5,
        )
        self.assertFalse(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).exists()
        )

    def test_rejection_is_final_without_reason_storage_or_display(self):
        document_request = self.create_request()
        self.action(document_request, "start-verification")

        response = self.action(
            document_request,
            "reject",
            {},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], DocumentRequest.Status.REJECTED)
        document_request.refresh_from_db()
        notification = Notification.objects.get(
            recipient=self.student,
            request=document_request,
            title="Request Rejected",
        )
        self.assertNotIn("Reason:", notification.body)

        self.client.force_authenticate(self.student)
        detail = self.client.get(f"/api/v1/requests/{document_request.pk}/")
        self.assertNotIn("rejection_reason", detail.data)
        self.assertTrue(
            all(event["actor"] == "Records Office" for event in detail.data["timeline"])
        )

    def test_invalid_action_for_current_status_returns_409(self):
        action_payloads = {
            "confirm-complete": {"completeness_confirmed": True},
            "reject": {},
            "mark-ready": {"release_instructions": "Claim at the office."},
            "release": {
                "recipient_name": "Test Student",
                "delivery_method": "Pickup",
            },
        }
        for action, payload in action_payloads.items():
            with self.subTest(action=action):
                document_request = self.create_request(assigned_to=self.records_user)
                response = self.action(document_request, action, payload)
                self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
                self.assertEqual(
                    response.data["error"]["code"],
                    "invalid_transition",
                )
                document_request.refresh_from_db()
                self.assertEqual(document_request.status, DocumentRequest.Status.SUBMITTED)

    def test_closed_requests_reject_every_action(self):
        document_request = self.create_request()
        self.action(document_request, "start-verification")
        self.action(
            document_request,
            "reject",
            {},
        )
        action_payloads = {
            "start-verification": {},
            "confirm-complete": {"completeness_confirmed": True},
            "reject": {},
            "mark-ready": {"release_instructions": "Claim at the office."},
            "release": {
                "recipient_name": "Test Student",
                "delivery_method": "Pickup",
            },
        }
        for action, payload in action_payloads.items():
            with self.subTest(action=action):
                response = self.action(document_request, action, payload)
                self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_action_inputs_enforce_completeness_and_instructions(self):
        confirm_request = self.create_request()
        self.action(confirm_request, "start-verification")
        confirm_response = self.action(
            confirm_request,
            "confirm-complete",
            {"completeness_confirmed": False},
        )

        ready_request = self.create_request()
        self.action(ready_request, "start-verification")
        self.action(
            ready_request,
            "confirm-complete",
            {"completeness_confirmed": True},
        )
        ready_response = self.action(
            ready_request,
            "mark-ready",
            {"release_instructions": ""},
        )

        self.assertEqual(confirm_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("completeness_confirmed", confirm_response.data["error"]["details"])
        self.assertEqual(ready_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("release_instructions", ready_response.data["error"]["details"])

    def test_delivery_method_accepts_required_free_text_without_cross_field_policy(self):
        document_request = self.advance_to_ready(self.create_request())

        response = self.action(
            document_request,
            "release",
            {
                "recipient_name": "Representative Person",
                "delivery_method": "Release through an authorized representative",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.RELEASED)
        self.assertEqual(
            document_request.release_record.delivery_method,
            "Release through an authorized representative",
        )

    def test_only_assignee_or_admin_can_act(self):
        document_request = self.create_request(assigned_to=self.other_records_user)

        denied = self.action(document_request, "start-verification")
        allowed = self.action(
            document_request,
            "start-verification",
            user=self.admin_user,
        )

        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        document_request.refresh_from_db()
        self.assertEqual(document_request.assigned_to, self.other_records_user)

    def test_student_cannot_call_staff_workflow(self):
        document_request = self.create_request()

        response = self.action(
            document_request,
            "start-verification",
            user=self.student,
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["error"]["code"], "forbidden")


class WorkflowServiceAtomicityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-WORKFLOW-ATOMIC")
        cls.records_user = create_staff("workflow.atomic.records")
        cls.document_type = get_document_type("WF-ATOMIC", "Atomic Workflow Document")

    def create_request(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Atomic workflow test",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=self.records_user
        )
        document_request.refresh_from_db()
        return document_request

    def test_notification_failure_rolls_back_status_and_events(self):
        document_request = self.create_request()

        with (
            patch(
                "docrequests.services.Notification.objects.create",
                side_effect=RuntimeError("notification failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            start_verification(
                request_id=document_request.pk,
                actor=self.records_user,
            )

        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.SUBMITTED)
        self.assertEqual(document_request.assigned_to, self.records_user)
        self.assertEqual(document_request.events.count(), 1)
        self.assertEqual(
            Notification.objects.filter(
                request=document_request,
                recipient=self.student,
                kind=Notification.Kind.STATUS_CHANGED,
            ).count(),
            1,
        )

    def test_release_notification_failure_rolls_back_record_event_and_status(self):
        document_request = self.create_request()
        start_verification(request_id=document_request.pk, actor=self.records_user)
        confirm_complete(
            request_id=document_request.pk,
            actor=self.records_user,
            completeness_confirmed=True,
        )
        mark_ready(
            request_id=document_request.pk,
            actor=self.records_user,
            release_instructions="Claim at the Records Office.",
        )
        events_before = document_request.events.count()

        with (
            patch(
                "docrequests.services.Notification.objects.create",
                side_effect=RuntimeError("notification failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            release_request(
                request_id=document_request.pk,
                actor=self.records_user,
                recipient_name="Test Student",
                delivery_method="Records Office pickup",
            )

        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.READY_FOR_RELEASE)
        self.assertIsNone(document_request.released_at)
        self.assertFalse(ReleaseRecord.objects.filter(request=document_request).exists())
        self.assertEqual(document_request.events.count(), events_before)

    def test_direct_invalid_transition_raises_domain_error(self):
        document_request = self.create_request()
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=self.records_user
        )

        with self.assertRaises(InvalidTransitionError):
            confirm_complete(
                request_id=document_request.pk,
                actor=self.records_user,
                completeness_confirmed=True,
            )


class RequestNumberConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.student = create_student("2026-CONCURRENT")
        self.document_type_ids = [
            get_document_type(f"CONCURRENT-{number}", f"Concurrent Type {number}").pk
            for number in range(20)
        ]

    def submit_request(self, number):
        connections.close_all()
        try:
            student = User.objects.get(pk=self.student.pk)
            document_type = DocumentType.objects.get(pk=self.document_type_ids[number])
            document_request = create_document_request(
                student=student,
                document_type=document_type,
                copies=1,
                purpose=f"Concurrent request {number}",
            )
            return document_request.request_number
        finally:
            connections.close_all()

    def test_twenty_concurrent_submissions_get_unique_sequential_numbers(self):
        with ThreadPoolExecutor(max_workers=20) as executor:
            request_numbers = list(executor.map(self.submit_request, range(20)))

        current_year = timezone.localtime(timezone.now()).year
        expected = {f"DR-{current_year}-{number:06d}" for number in range(1, 21)}
        self.assertEqual(set(request_numbers), expected)
        self.assertEqual(len(request_numbers), len(set(request_numbers)))
        self.assertEqual(RequestCounter.objects.get(year=current_year).last_number, 20)
        self.assertEqual(DocumentRequest.objects.count(), 20)
        self.assertEqual(RequestEvent.objects.count(), 20)
