from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from unittest.mock import patch

from django.db import connections
from django.core.exceptions import ValidationError
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile, User
from catalog.models import DocumentType
from notifications.models import Notification

from .models import DocumentRequest, RequestAttachment, RequestEvent
from .services import assign_document_request, create_document_request


def create_student(username, first_name="Test", last_name="Student"):
    student = User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        first_name=first_name,
        last_name=last_name,
        role=User.Role.STUDENT,
    )
    StudentProfile.objects.create(
        user=student,
        student_number=username,
        program="BS Information Technology",
        year_level="4",
    )
    return student


def create_staff(username, role=User.Role.RECORDS, **overrides):
    values = {
        "password": "TemporaryPass123!",
        "first_name": "Records",
        "last_name": "Officer",
        "role": role,
    }
    values.update(overrides)
    return User.objects.create_user(username=username, **values)


class StaffQueueApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-QUEUE-001", "Alice", "Santos")
        cls.other_student = create_student("2026-QUEUE-002", "Bruno", "Reyes")
        cls.records_user = create_staff("queue.records")
        cls.other_records_user = create_staff("queue.other")
        cls.admin_user = create_staff(
            "queue.admin",
            User.Role.ADMIN,
            first_name="Ada",
            last_name="Administrator",
        )
        cls.first_type = DocumentType.objects.create(
            code="QUEUE-A",
            name="Queue Document A",
        )
        cls.second_type = DocumentType.objects.create(
            code="QUEUE-B",
            name="Queue Document B",
        )
        cls.assigned_request = create_document_request(
            student=cls.student,
            document_type=cls.first_type,
            copies=1,
            purpose="Assigned queue request",
        )
        cls.unassigned_request = create_document_request(
            student=cls.other_student,
            document_type=cls.second_type,
            copies=1,
            purpose="Unassigned queue request",
        )
        cls.other_assigned_request = create_document_request(
            student=cls.student,
            document_type=cls.second_type,
            copies=1,
            purpose="Other assignee queue request",
        )
        DocumentRequest.objects.filter(pk=cls.assigned_request.pk).update(
            assigned_to=cls.records_user,
            status=DocumentRequest.Status.UNDER_VERIFICATION,
            submitted_at=timezone.make_aware(datetime(2026, 11, 20, 8, 0)),
        )
        DocumentRequest.objects.filter(pk=cls.unassigned_request.pk).update(
            submitted_at=timezone.make_aware(datetime(2026, 11, 21, 12, 0)),
        )
        DocumentRequest.objects.filter(pk=cls.other_assigned_request.pk).update(
            assigned_to=cls.other_records_user,
            status=DocumentRequest.Status.FOR_PROCESSING,
            submitted_at=timezone.make_aware(datetime(2026, 11, 22, 9, 0)),
        )
        for document_request in (
            cls.assigned_request,
            cls.unassigned_request,
            cls.other_assigned_request,
        ):
            document_request.refresh_from_db()

        RequestEvent.objects.create(
            request=cls.assigned_request,
            event_type=RequestEvent.EventType.ASSIGNED,
            from_status=DocumentRequest.Status.SUBMITTED,
            to_status=DocumentRequest.Status.SUBMITTED,
            actor=cls.admin_user,
            note="Assigned by administrator.",
        )
        RequestAttachment.objects.create(
            request=cls.assigned_request,
            file="request-attachments/test/opaque.pdf",
            original_name="school-id.pdf",
            content_type="application/pdf",
            size=100,
        )

    def list_as(self, user, params=None):
        self.client.force_authenticate(user)
        return self.client.get("/api/v1/staff/requests/", params or {})

    def detail_as(self, document_request, user):
        self.client.force_authenticate(user)
        return self.client.get(f"/api/v1/staff/requests/{document_request.pk}/")

    def test_records_and_admin_see_whole_queue_summary_newest_first(self):
        expected_ids = [
            self.other_assigned_request.pk,
            self.unassigned_request.pk,
            self.assigned_request.pk,
        ]
        for user in (self.records_user, self.admin_user):
            with self.subTest(role=user.role):
                response = self.list_as(user)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["count"], 3)
                self.assertEqual(
                    [item["id"] for item in response.data["results"]],
                    expected_ids,
                )
                summary = response.data["results"][0]
                self.assertIn("student", summary)
                self.assertIn("assigned_to", summary)
                self.assertNotIn("purpose", summary)
                self.assertNotIn("attachments", summary)
                self.assertNotIn("timeline", summary)

    def test_queue_rejects_student_and_anonymous_users(self):
        student = self.list_as(self.student)
        anonymous = self.list_as(None)

        self.assertEqual(student.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_queue_filters_assignee_status_type_and_manila_dates(self):
        cases = (
            ({"assigned": "me"}, [self.assigned_request.pk]),
            ({"assigned": "unassigned"}, [self.unassigned_request.pk]),
            (
                {"status": DocumentRequest.Status.FOR_PROCESSING},
                [self.other_assigned_request.pk],
            ),
            (
                {"document_type": self.second_type.pk},
                [self.other_assigned_request.pk, self.unassigned_request.pk],
            ),
            (
                {"submitted_from": "2026-11-21", "submitted_to": "2026-11-21"},
                [self.unassigned_request.pk],
            ),
        )
        for params, expected_ids in cases:
            with self.subTest(params=params):
                response = self.list_as(self.records_user, params)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    [item["id"] for item in response.data["results"]],
                    expected_ids,
                )

        admin_me = self.list_as(self.admin_user, {"assigned": "me"})
        self.assertEqual(admin_me.data["count"], 0)

    def test_queue_searches_request_number_student_number_and_name_terms(self):
        cases = (
            (self.unassigned_request.request_number.lower(), [self.unassigned_request.pk]),
            ("queue-002", [self.unassigned_request.pk]),
            ("bruno", [self.unassigned_request.pk]),
            (
                "alice santos",
                [self.other_assigned_request.pk, self.assigned_request.pk],
            ),
        )
        for query, expected_ids in cases:
            with self.subTest(query=query):
                response = self.list_as(self.records_user, {"search": query})
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    [item["id"] for item in response.data["results"]],
                    expected_ids,
                )

    def test_queue_rejects_invalid_filters(self):
        invalid_filters = (
            {"status": "INVALID"},
            {"assigned": "someone"},
            {"document_type": "abc"},
            {"submitted_from": "not-a-date"},
            {"submitted_from": "2026-11-22", "submitted_to": "2026-11-21"},
        )
        for params in invalid_filters:
            with self.subTest(params=params):
                response = self.list_as(self.records_user, params)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(response.data["error"]["code"], "validation_error")

    def test_staff_queue_paginates_at_twenty_items(self):
        for number in range(18):
            DocumentRequest.objects.create(
                request_number=f"DR-2025-{900000 + number:06d}",
                student=self.student,
                document_type=self.first_type,
                copies=1,
                purpose=f"Queue pagination request {number}",
            )

        first_page = self.list_as(self.records_user)
        second_page = self.list_as(self.records_user, {"page": 2})

        self.assertEqual(first_page.data["count"], 21)
        self.assertEqual(len(first_page.data["results"]), 20)
        self.assertEqual(len(second_page.data["results"]), 1)

    def test_records_detail_requires_assignment_but_admin_can_open_any_request(self):
        assigned = self.detail_as(self.assigned_request, self.records_user)
        unassigned = self.detail_as(self.unassigned_request, self.records_user)
        other_assignee = self.detail_as(self.other_assigned_request, self.records_user)
        admin = self.detail_as(self.unassigned_request, self.admin_user)

        self.assertEqual(assigned.status_code, status.HTTP_200_OK)
        self.assertEqual(unassigned.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(other_assignee.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(admin.status_code, status.HTTP_200_OK)

    def test_staff_detail_returns_names_assignee_and_safe_attachment_metadata(self):
        response = self.detail_as(self.assigned_request, self.records_user)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["purpose"], self.assigned_request.purpose)
        self.assertEqual(response.data["student"]["student_number"], self.student.username)
        self.assertEqual(response.data["assigned_to"]["id"], self.records_user.pk)
        self.assertEqual(response.data["attachments"][0]["original_name"], "school-id.pdf")
        self.assertNotIn("file", response.data["attachments"][0])
        self.assertNotIn("url", response.data["attachments"][0])
        self.assertIn("Ada Administrator", [event["actor"] for event in response.data["timeline"]])

    def test_staff_detail_rejects_student_anonymous_and_missing_request(self):
        student = self.detail_as(self.assigned_request, self.student)
        anonymous = self.detail_as(self.assigned_request, None)
        self.client.force_authenticate(self.admin_user)
        missing = self.client.get("/api/v1/staff/requests/999999/")

        self.assertEqual(student.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)


class AssignmentApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-ASSIGNMENT", "Casey", "Student")
        cls.records_user = create_staff("assignment.records")
        cls.other_records_user = create_staff("assignment.other")
        cls.inactive_records_user = create_staff(
            "assignment.inactive",
            is_active=False,
        )
        cls.admin_user = create_staff(
            "assignment.admin",
            User.Role.ADMIN,
            first_name="Assigning",
            last_name="Administrator",
        )
        cls.inactive_admin = create_staff(
            "assignment.inactive.admin",
            User.Role.ADMIN,
            is_active=False,
        )
        cls.document_type = DocumentType.objects.create(
            code="ASSIGN",
            name="Assignment Test Document",
        )

    def create_request(self):
        return create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Assignment API test",
        )

    def assign(self, document_request, assignee, user="admin", data=None):
        actor = self.admin_user if user == "admin" else user
        self.client.force_authenticate(actor)
        payload = {"assignee_id": assignee.pk} if data is None else data
        return self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/assign/",
            payload,
            format="json",
        )

    def test_admin_assigns_once_with_event_and_without_assignment_notification(self):
        document_request = self.create_request()

        assigned = self.assign(document_request, self.records_user)
        reassigned = self.assign(document_request, self.other_records_user)

        self.assertEqual(assigned.status_code, status.HTTP_200_OK)
        self.assertEqual(assigned.data["assigned_to"]["id"], self.records_user.pk)
        self.assertEqual(reassigned.status_code, status.HTTP_400_BAD_REQUEST)
        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.SUBMITTED)
        self.assertEqual(document_request.assigned_to, self.records_user)
        events = document_request.events.exclude(event_type=RequestEvent.EventType.CREATED)
        self.assertEqual(
            list(events.values_list("event_type", flat=True)),
            [RequestEvent.EventType.ASSIGNED],
        )
        self.assertTrue(all(event.actor == self.admin_user for event in events))
        self.assertTrue(
            all(event.from_status == event.to_status == document_request.status for event in events)
        )
        self.assertEqual(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).count(),
            0,
        )

        self.client.force_authenticate(self.student)
        student_detail = self.client.get(f"/api/v1/requests/{document_request.pk}/")
        self.assertTrue(
            all(event["actor"] == "Records Office" for event in student_detail.data["timeline"])
        )
        self.assertNotIn("Assigning", str(student_detail.data))

    def test_assignment_rejects_invalid_targets_and_same_assignee_without_writes(self):
        document_request = self.create_request()
        invalid_cases = (
            ({"assignee_id": self.inactive_records_user.pk}, "inactive"),
            ({"assignee_id": self.student.pk}, "student"),
            ({"assignee_id": self.admin_user.pk}, "admin"),
            ({"assignee_id": 999999}, "missing"),
            ({}, "required"),
            ({"assignee_id": None}, "null"),
        )
        for payload, label in invalid_cases:
            with self.subTest(case=label):
                response = self.assign(
                    document_request,
                    self.records_user,
                    data=payload,
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        document_request.refresh_from_db()
        self.assertIsNone(document_request.assigned_to)
        self.assertEqual(document_request.events.count(), 1)
        self.assertFalse(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).exists()
        )

        successful = self.assign(document_request, self.records_user)
        events_before = document_request.events.count()
        notifications_before = Notification.objects.filter(request=document_request).count()
        duplicate = self.assign(document_request, self.records_user)
        self.assertEqual(successful.status_code, status.HTTP_200_OK)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(document_request.events.count(), events_before)
        self.assertEqual(
            Notification.objects.filter(request=document_request).count(),
            notifications_before,
        )

    def test_closed_requests_cannot_be_assigned(self):
        rejected = self.create_request()
        released = self.create_request()
        DocumentRequest.objects.filter(pk=rejected.pk).update(
            status=DocumentRequest.Status.REJECTED,
        )
        DocumentRequest.objects.filter(pk=released.pk).update(
            status=DocumentRequest.Status.RELEASED,
            released_at=timezone.now(),
        )

        for document_request in (rejected, released):
            with self.subTest(status=document_request.status):
                response = self.assign(document_request, self.records_user)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                document_request.refresh_from_db()
                self.assertIsNone(document_request.assigned_to)

    def test_only_active_administrator_can_assign(self):
        document_request = self.create_request()

        for user, expected in (
            (self.records_user, status.HTTP_403_FORBIDDEN),
            (self.student, status.HTTP_403_FORBIDDEN),
            (self.inactive_admin, status.HTTP_403_FORBIDDEN),
            (None, status.HTTP_401_UNAUTHORIZED),
        ):
            with self.subTest(user=getattr(user, "username", "anonymous")):
                response = self.assign(document_request, self.records_user, user=user)
                self.assertEqual(response.status_code, expected)

        document_request.refresh_from_db()
        self.assertIsNone(document_request.assigned_to)


class WorkflowAuthorizationOrderingTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-WORKFLOW-RBAC")
        cls.records_user = create_staff("workflow.rbac.records")
        cls.other_records_user = create_staff("workflow.rbac.other")
        cls.document_type = DocumentType.objects.create(
            code="WORKFLOW-RBAC",
            name="Workflow Authorization Document",
        )

    def test_non_assignee_receives_403_before_payload_or_state_feedback(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Workflow authorization ordering",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=self.other_records_user,
        )
        self.client.force_authenticate(self.records_user)

        malformed = self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/confirm-complete/",
            {},
            format="json",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            status=DocumentRequest.Status.RELEASED,
            released_at=timezone.now(),
        )
        closed = self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/start-verification/",
            {},
            format="json",
        )

        self.assertEqual(malformed.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(closed.status_code, status.HTTP_403_FORBIDDEN)

    def test_records_personnel_cannot_claim_unassigned_request_on_start(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Unassigned workflow request",
        )
        self.client.force_authenticate(self.records_user)

        response = self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/start-verification/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        document_request.refresh_from_db()
        self.assertIsNone(document_request.assigned_to_id)
        self.assertEqual(document_request.status, DocumentRequest.Status.SUBMITTED)


class AssignmentAtomicityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-ASSIGN-ATOMIC")
        cls.records_user = create_staff("assignment.atomic.records")
        cls.admin_user = create_staff("assignment.atomic.admin", User.Role.ADMIN)
        cls.document_type = DocumentType.objects.create(
            code="ASSIGN-ATOMIC",
            name="Assignment Atomicity Document",
        )

    def create_request(self):
        return create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Atomic assignment",
        )

    def test_event_failure_rolls_back_assignment(self):
        document_request = self.create_request()

        with (
            patch(
                "docrequests.services.RequestEvent.objects.create",
                side_effect=RuntimeError("event failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            assign_document_request(
                request_id=document_request.pk,
                actor=self.admin_user,
                assignee=self.records_user,
            )

        document_request.refresh_from_db()
        self.assertIsNone(document_request.assigned_to)
        self.assertEqual(document_request.events.count(), 1)
        self.assertFalse(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).exists()
        )

    def test_assignment_does_not_create_staff_notification(self):
        document_request = self.create_request()

        assign_document_request(
            request_id=document_request.pk,
            actor=self.admin_user,
            assignee=self.records_user,
        )

        document_request.refresh_from_db()
        self.assertEqual(document_request.assigned_to, self.records_user)
        self.assertEqual(document_request.events.count(), 2)
        self.assertFalse(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).exists()
        )


class AssignmentConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.student = create_student("2026-ASSIGN-CONCURRENT")
        self.first_records_user = create_staff("assignment.concurrent.first")
        self.second_records_user = create_staff("assignment.concurrent.second")
        self.first_admin = create_staff(
            "assignment.concurrent.admin.first",
            User.Role.ADMIN,
        )
        self.second_admin = create_staff(
            "assignment.concurrent.admin.second",
            User.Role.ADMIN,
        )
        self.document_type = DocumentType.objects.create(
            code="ASSIGN-CONCURRENT",
            name="Concurrent Assignment Document",
        )
        self.document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Concurrent assignment",
        )
        self.barrier = Barrier(2)

    def assign(self, actor_id, assignee_id):
        connections.close_all()
        try:
            actor = User.objects.get(pk=actor_id)
            assignee = User.objects.get(pk=assignee_id)
            self.barrier.wait()
            result = assign_document_request(
                request_id=self.document_request.pk,
                actor=actor,
                assignee=assignee,
            )
            return result.assigned_to_id
        finally:
            connections.close_all()

    def test_second_administrator_cannot_overwrite_initial_assignment(self):
        assign_document_request(
            request_id=self.document_request.pk,
            actor=self.first_admin,
            assignee=self.first_records_user,
        )
        with self.assertRaises(ValidationError):
            assign_document_request(
                request_id=self.document_request.pk,
                actor=self.second_admin,
                assignee=self.second_records_user,
            )

        self.document_request.refresh_from_db()
        assignment_events = self.document_request.events.exclude(
            event_type=RequestEvent.EventType.CREATED
        )
        self.assertEqual(
            list(assignment_events.values_list("event_type", flat=True)),
            [RequestEvent.EventType.ASSIGNED],
        )
        self.assertIn(
            self.document_request.assigned_to_id,
            {self.first_records_user.pk},
        )
        self.assertEqual(
            set(
                Notification.objects.filter(
                    request=self.document_request,
                ).exclude(recipient=self.student).values_list("recipient_id", flat=True)
            ),
            set(),
        )
