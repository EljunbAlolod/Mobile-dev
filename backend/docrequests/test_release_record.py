from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile, User
from catalog.models import DocumentType
from notifications.models import Notification

from .models import DocumentRequest, ReleaseRecord, RequestEvent
from .services import (
    confirm_complete,
    create_document_request,
    mark_ready,
    release_request,
    start_verification,
)


def create_student(username):
    student = User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        first_name="Release",
        last_name="Student",
        role=User.Role.STUDENT,
    )
    StudentProfile.objects.create(
        user=student,
        student_number=username,
        program="BS Information Technology",
        year_level="4",
    )
    return student


def create_staff(username, role=User.Role.RECORDS):
    return User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        role=role,
    )


def advance_to_ready(student, document_type, records_user):
    document_request = create_document_request(
        student=student,
        document_type=document_type,
        copies=1,
        purpose="Release record verification",
    )
    DocumentRequest.objects.filter(pk=document_request.pk).update(
        assigned_to=records_user
    )
    start_verification(request_id=document_request.pk, actor=records_user)
    confirm_complete(
        request_id=document_request.pk,
        actor=records_user,
        completeness_confirmed=True,
    )
    mark_ready(
        request_id=document_request.pk,
        actor=records_user,
        release_instructions="Claim at the Records Office.",
    )
    document_request.refresh_from_db()
    return document_request


class ReleaseRecordApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-RELEASE")
        cls.records_user = create_staff("release.records")
        cls.other_records_user = create_staff("release.other")
        cls.admin_user = create_staff("release.admin", User.Role.ADMIN)
        cls.document_type = DocumentType.objects.create(
            code="RELEASE",
            name="Release Record Document",
        )

    def ready_request(self):
        return advance_to_ready(
            self.student,
            self.document_type,
            self.records_user,
        )

    def release(self, document_request, payload, user=None):
        self.client.force_authenticate(user or self.records_user)
        return self.client.post(
            f"/api/v1/staff/requests/{document_request.pk}/release/",
            payload,
            format="json",
        )

    def test_release_records_required_recipient_delivery_date_and_staff_action(self):
        document_request = self.ready_request()
        before = timezone.now()

        response = self.release(
            document_request,
            {
                "recipient_name": "Authorized Recipient",
                "delivery_method": "Campus courier to department office",
            },
        )
        after = timezone.now()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document_request.refresh_from_db()
        release_record = document_request.release_record
        self.assertEqual(document_request.status, DocumentRequest.Status.RELEASED)
        self.assertEqual(document_request.released_at, release_record.released_at)
        self.assertGreaterEqual(release_record.released_at, before)
        self.assertLessEqual(release_record.released_at, after)
        self.assertEqual(release_record.recipient_name, "Authorized Recipient")
        self.assertEqual(
            release_record.delivery_method,
            "Campus courier to department office",
        )
        self.assertEqual(release_record.released_by, self.records_user)
        event = document_request.events.last()
        self.assertEqual(event.event_type, RequestEvent.EventType.RELEASE_RECORDED)
        self.assertEqual(event.note, "")
        self.assertTrue(
            Notification.objects.filter(
                request=document_request,
                recipient=self.student,
                title="Request Released",
            ).exists()
        )

    def test_release_requires_nonblank_recipient_and_free_text_delivery_method(self):
        cases = (
            ({"recipient_name": "", "delivery_method": "Pickup"}, "recipient_name"),
            ({"recipient_name": "Recipient", "delivery_method": ""}, "delivery_method"),
            ({"recipient_name": "Recipient"}, "delivery_method"),
        )
        for payload, field in cases:
            with self.subTest(field=field):
                document_request = self.ready_request()
                response = self.release(document_request, payload)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data["error"]["details"])
                document_request.refresh_from_db()
                self.assertEqual(
                    document_request.status,
                    DocumentRequest.Status.READY_FOR_RELEASE,
                )
                self.assertFalse(
                    ReleaseRecord.objects.filter(request=document_request).exists()
                )

    def test_removed_release_extras_are_rejected_and_not_exposed(self):
        document_request = self.ready_request()
        response = self.release(
            document_request,
            {
                "recipient_name": "Release Student",
                "delivery_method": "In person",
                "recipient_type": "SELF",
                "representative_verified": True,
                "tracking_number": "TRACK-1",
                "remarks": "Removed field",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            set(response.data["error"]["details"]),
            {
                "recipient_type",
                "representative_verified",
                "tracking_number",
                "remarks",
            },
        )

        successful = self.release(
            document_request,
            {
                "recipient_name": "Release Student",
                "delivery_method": "In person",
            },
        )
        self.assertEqual(successful.status_code, status.HTTP_200_OK)
        release_data = successful.data["release_record"]
        self.assertEqual(
            set(release_data),
            {"released_at", "recipient_name", "delivery_method", "released_by"},
        )

    def test_release_timestamp_and_staff_identity_are_server_owned(self):
        document_request = self.ready_request()
        before = timezone.now()
        response = self.release(
            document_request,
            {
                "recipient_name": "R" * 150,
                "delivery_method": "D" * 150,
            },
        )
        after = timezone.now()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document_request.refresh_from_db()
        release_record = document_request.release_record
        self.assertEqual(release_record.released_by, self.records_user)
        self.assertGreaterEqual(release_record.released_at, before)
        self.assertLessEqual(release_record.released_at, after)
        self.assertEqual(release_record.released_at.utcoffset(), timedelta(0))

    def test_student_masks_releasing_staff_while_staff_retains_audit_identity(self):
        document_request = self.ready_request()
        self.release(
            document_request,
            {"recipient_name": "Release Student", "delivery_method": "Pickup"},
        )

        self.client.force_authenticate(self.student)
        student_detail = self.client.get(f"/api/v1/requests/{document_request.pk}/")
        self.client.force_authenticate(self.records_user)
        staff_detail = self.client.get(
            f"/api/v1/staff/requests/{document_request.pk}/"
        )

        self.assertEqual(
            student_detail.data["release_record"]["released_by"],
            "Records Office",
        )
        self.assertEqual(
            staff_detail.data["release_record"]["released_by"]["id"],
            self.records_user.pk,
        )

    def test_release_enforces_status_and_assignee_authorization(self):
        document_request = self.ready_request()
        payload = {"recipient_name": "Release Student", "delivery_method": "Pickup"}

        for user, expected in (
            (self.other_records_user, status.HTTP_403_FORBIDDEN),
            (self.student, status.HTTP_403_FORBIDDEN),
            (None, status.HTTP_401_UNAUTHORIZED),
        ):
            with self.subTest(user=getattr(user, "username", "anonymous")):
                self.client.force_authenticate(user)
                response = self.client.post(
                    f"/api/v1/staff/requests/{document_request.pk}/release/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, expected)

        self.assertEqual(
            self.release(document_request, payload).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.release(document_request, payload).status_code,
            status.HTTP_409_CONFLICT,
        )


class ReleaseAtomicityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-RELEASE-ATOMIC")
        cls.records_user = create_staff("release.atomic.records")
        cls.document_type = DocumentType.objects.create(
            code="RELEASE-ATOMIC",
            name="Atomic Release Document",
        )

    def test_release_service_preserves_complete_audit_record(self):
        document_request = advance_to_ready(
            self.student,
            self.document_type,
            self.records_user,
        )
        release_request(
            request_id=document_request.pk,
            actor=self.records_user,
            recipient_name="Release Student",
            delivery_method="Records Office pickup",
        )

        document_request.refresh_from_db()
        self.assertEqual(document_request.status, DocumentRequest.Status.RELEASED)
        self.assertEqual(document_request.events.last().actor, self.records_user)
        self.assertEqual(document_request.release_record.released_by, self.records_user)
