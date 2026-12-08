from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile, User
from catalog.models import DocumentType
from docrequests.models import DocumentRequest, ReleaseRecord, RequestCounter, RequestEvent
from docrequests.services import (
    confirm_complete,
    create_document_request,
    mark_ready,
    reject_request,
    release_request,
    start_verification,
)

from .models import Notification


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


def create_staff(username, role=User.Role.RECORDS):
    return User.objects.create_user(
        username=username,
        password="TemporaryPass123!",
        role=role,
    )


class NotificationApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-NOTIFICATIONS")
        cls.records_user = create_staff("notifications.records")
        cls.admin_user = create_staff("notifications.admin", User.Role.ADMIN)
        cls.users = (cls.student, cls.records_user, cls.admin_user)
        cls.notifications = {}
        for user in cls.users:
            read_notification = Notification.objects.create(
                recipient=user,
                kind=Notification.Kind.STATUS_CHANGED,
                title=f"Read notification for {user.username}",
                body="Already read.",
                read_at=timezone.now(),
            )
            unread_notification = Notification.objects.create(
                recipient=user,
                kind=Notification.Kind.STATUS_CHANGED,
                title=f"Unread notification for {user.username}",
                body="Still unread.",
            )
            cls.notifications[user.pk] = (read_notification, unread_notification)

    def list_as(self, user, params=None):
        self.client.force_authenticate(user)
        return self.client.get("/api/v1/notifications/", params or {})

    def test_all_roles_list_only_their_own_notifications_with_unread_count(self):
        for user in self.users:
            with self.subTest(role=user.role):
                response = self.list_as(user)
                expected_ids = [
                    self.notifications[user.pk][1].pk,
                    self.notifications[user.pk][0].pk,
                ]
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["count"], 2)
                self.assertEqual(response.data["unread_count"], 1)
                self.assertEqual(
                    [item["id"] for item in response.data["results"]],
                    expected_ids,
                )
                self.assertTrue(
                    all("recipient" not in item for item in response.data["results"])
                )

        anonymous = self.list_as(None)
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unread_filter_accepts_only_true(self):
        response = self.list_as(self.student, {"unread": "true"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["unread_count"], 1)
        self.assertIsNone(response.data["results"][0]["read_at"])

        for value in ("false", "invalid", "1"):
            with self.subTest(value=value):
                invalid = self.list_as(self.student, {"unread": value})
                self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(invalid.data["error"]["code"], "validation_error")

    def test_notification_inbox_paginates_at_twenty(self):
        for number in range(19):
            Notification.objects.create(
                recipient=self.student,
                kind=Notification.Kind.STATUS_CHANGED,
                title=f"Pagination notification {number}",
                body="Pagination test.",
            )

        first_page = self.list_as(self.student)
        second_page = self.list_as(self.student, {"page": 2})

        self.assertEqual(first_page.data["count"], 21)
        self.assertEqual(first_page.data["unread_count"], 20)
        self.assertEqual(len(first_page.data["results"]), 20)
        self.assertEqual(second_page.data["count"], 21)
        self.assertEqual(second_page.data["unread_count"], 20)
        self.assertEqual(len(second_page.data["results"]), 1)

    def test_mark_one_read_is_server_owned_idempotent_and_private(self):
        unread = self.notifications[self.student.pk][1]
        before = timezone.now()
        self.client.force_authenticate(self.student)

        first = self.client.post(f"/api/v1/notifications/{unread.pk}/read/")
        after = timezone.now()
        first_read_at = first.data["read_at"]
        second = self.client.post(f"/api/v1/notifications/{unread.pk}/read/")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        unread.refresh_from_db()
        self.assertGreaterEqual(unread.read_at, before)
        self.assertLessEqual(unread.read_at, after)
        self.assertTrue(timezone.is_aware(unread.read_at))
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(second.data["read_at"], first_read_at)

        foreign = self.notifications[self.records_user.pk][1]
        foreign_response = self.client.post(
            f"/api/v1/notifications/{foreign.pk}/read/"
        )
        missing_response = self.client.post("/api/v1/notifications/999999/read/")
        self.assertEqual(foreign_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(missing_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(foreign_response.data, missing_response.data)
        foreign.refresh_from_db()
        self.assertIsNone(foreign.read_at)

    def test_mark_all_read_changes_only_existing_unread_owned_rows(self):
        first_extra = Notification.objects.create(
            recipient=self.student,
            kind=Notification.Kind.STATUS_CHANGED,
            title="First extra",
            body="Unread.",
        )
        second_extra = Notification.objects.create(
            recipient=self.student,
            kind=Notification.Kind.STATUS_CHANGED,
            title="Second extra",
            body="Unread.",
        )
        existing_read = self.notifications[self.student.pk][0]
        existing_read_at = existing_read.read_at
        foreign = self.notifications[self.records_user.pk][1]
        self.client.force_authenticate(self.student)

        response = self.client.post("/api/v1/notifications/read-all/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        own_unread_ids = [
            self.notifications[self.student.pk][1].pk,
            first_extra.pk,
            second_extra.pk,
        ]
        read_times = set(
            Notification.objects.filter(pk__in=own_unread_ids).values_list(
                "read_at", flat=True
            )
        )
        self.assertEqual(len(read_times), 1)
        self.assertNotIn(None, read_times)
        existing_read.refresh_from_db()
        self.assertEqual(existing_read.read_at, existing_read_at)
        foreign.refresh_from_db()
        self.assertIsNone(foreign.read_at)

        preserved_times = list(
            Notification.objects.filter(pk__in=own_unread_ids).values_list(
                "read_at", flat=True
            )
        )
        repeated = self.client.post("/api/v1/notifications/read-all/")
        self.assertEqual(repeated.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            list(
                Notification.objects.filter(pk__in=own_unread_ids).values_list(
                    "read_at", flat=True
                )
            ),
            preserved_times,
        )


class NotificationDeliveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-NOTIFY-DELIVERY")
        cls.records_user = create_staff("notify.delivery.records")
        cls.document_type = DocumentType.objects.create(
            code="NOTIFY-DELIVERY",
            name="Notification Delivery Document",
        )

    def test_submission_and_every_status_change_notify_the_student(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Notification delivery workflow",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=self.records_user
        )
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
        release_request(
            request_id=document_request.pk,
            actor=self.records_user,
            recipient_name="Notification Student",
            delivery_method="Records Office pickup",
        )

        student_notifications = Notification.objects.filter(
            recipient=self.student,
            request=document_request,
            kind=Notification.Kind.STATUS_CHANGED,
        ).order_by("created_at", "id")
        self.assertEqual(
            list(student_notifications.values_list("title", flat=True)),
            [
                "Request Submitted",
                "Request Under Verification",
                "Request For Processing",
                "Request Ready for Release",
                "Request Released",
            ],
        )
        self.assertFalse(
            Notification.objects.filter(request=document_request).exclude(
                recipient=self.student
            ).exists()
        )

    def test_rejection_notification_contains_only_status(self):
        document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Notification rejection workflow",
        )
        DocumentRequest.objects.filter(pk=document_request.pk).update(
            assigned_to=self.records_user
        )
        start_verification(request_id=document_request.pk, actor=self.records_user)
        reject_request(
            request_id=document_request.pk,
            actor=self.records_user,
        )

        notification = Notification.objects.get(
            recipient=self.student,
            request=document_request,
            title="Request Rejected",
        )
        self.assertEqual(
            notification.body,
            f"Request {document_request.request_number} is now Rejected.",
        )

    def test_submission_notification_failure_rolls_back_request_event_and_counter(self):
        with (
            patch(
                "docrequests.services.Notification.objects.create",
                side_effect=RuntimeError("notification failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="Atomic submission notification",
            )

        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestEvent.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())
        self.assertFalse(Notification.objects.exists())
