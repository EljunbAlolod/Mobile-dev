from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.files.storage import InMemoryStorage
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import DocumentType
from docrequests.models import DocumentRequest, ReleaseRecord, RequestAttachment, RequestEvent
from docrequests.services import create_document_request
from notifications.models import Notification


PASSWORD = "Demo-Staff-Test-Pass123!"
Status = DocumentRequest.Status


class WebConsoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="2026-CONSOLE", first_name="Fake", last_name="Student", password=PASSWORD,
            role=User.Role.STUDENT,
        )
        cls.records = User.objects.create_user(
            username="console.records", first_name="Fake", last_name="Officer",
            password=PASSWORD, role=User.Role.RECORDS,
        )
        cls.other = User.objects.create_user(
            username="console.other", role=User.Role.RECORDS,
        )
        cls.admin = User.objects.create_user(
            username="console.admin", role=User.Role.ADMIN,
        )
        cls.inactive = User.objects.create_user(
            username="console.inactive", password=PASSWORD, role=User.Role.RECORDS,
            is_active=False,
        )
        cls.document_type = DocumentType.objects.create(
            name="Console Test Certificate", code="TEST-CONSOLE",
            default_release_instructions="Pick up from the fake records counter.",
        )
        cls.unassigned = create_document_request(
            student=cls.student, document_type=cls.document_type, copies=1,
            purpose="Private console test purpose",
        )
        cls.assigned = create_document_request(
            student=cls.student, document_type=cls.document_type, copies=1,
            purpose="Assigned test purpose",
        )
        cls.assigned.assigned_to = cls.records
        cls.assigned.save(update_fields=["assigned_to"])
        cls.foreign = create_document_request(
            student=cls.student, document_type=cls.document_type, copies=1,
            purpose="Other assignee private purpose",
        )
        cls.foreign.assigned_to = cls.other
        cls.foreign.save(update_fields=["assigned_to"])

    def url(self, name, *args):
        return reverse(f"webconsole:{name}", args=args)

    def action(self, item, action):
        return self.url("action", item.pk, action)

    def test_only_active_staff_can_use_session_login_and_open_console(self):
        dashboard = self.url("dashboard")
        login = self.url("login")
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")
        for user in (self.student, self.inactive):
            with self.subTest(user=user.username):
                response = self.client.post(login, {"username": user.username, "password": PASSWORD})
                self.assertTrue(response.context["form"].non_field_errors())
                self.assertNotIn("_auth_user_id", self.client.session)

        self.client.force_login(self.student)
        for name, args in (
            ("dashboard", ()), ("queue", ()), ("reports", ()),
            ("detail", (self.assigned.pk,)), ("assignment", (self.assigned.pk,)),
            ("action", (self.unassigned.pk, "start-verification")),
            ("attachment", (self.assigned.pk, 1)),
        ):
            with self.subTest(route=name):
                self.assertEqual(self.client.get(self.url(name, *args)).status_code, 403)
        self.client.logout()

        credentials = {"username": self.records.username, "password": PASSWORD}
        self.assertRedirects(self.client.post(login, {
            **credentials, "next": "https://example.com/elsewhere/",
        }), dashboard)
        response = self.client.get(dashboard)
        self.assertContains(response, "Dashboard")
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.get("/api/v1/reports/queue/").status_code, 401)

        self.records.is_active = False
        self.records.save(update_fields=["is_active"])
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")

    def test_csrf_protects_login_workflow_assignment_and_logout_over_https(self):
        client = Client(enforce_csrf_checks=True)
        login = self.url("login")
        credentials = {"username": self.records.username, "password": PASSWORD}
        origin = {"HTTP_ORIGIN": "https://testserver"}
        self.assertEqual(client.post(login, credentials, secure=True, **origin).status_code, 403)
        client.get(login, secure=True)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post(login, {
            **credentials, "csrfmiddlewaretoken": token,
        }, secure=True, **origin).status_code, 302)
        token = client.cookies["csrftoken"].value
        action_url = self.action(self.unassigned, "start-verification")
        self.assertEqual(client.post(action_url, secure=True, **origin).status_code, 403)
        self.assertEqual(client.post(action_url, {
            "csrfmiddlewaretoken": token,
        }, secure=True, HTTP_ORIGIN="https://example.com").status_code, 403)
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.status, Status.SUBMITTED)
        self.assertEqual(client.post(action_url, {"csrfmiddlewaretoken": token}, secure=True, **origin).status_code, 403)
        self.unassigned.refresh_from_db()
        self.assertIsNone(self.unassigned.assigned_to)

        logout = self.url("logout")
        self.assertEqual(client.get(logout, secure=True).status_code, 405)
        self.assertEqual(client.post(logout, secure=True, **origin).status_code, 403)
        self.assertEqual(client.post(logout, {"csrfmiddlewaretoken": token}, secure=True, **origin).status_code, 302)
        self.assertNotIn("_auth_user_id", client.session)

        client.force_login(self.admin)
        self.assertEqual(client.post(self.url("assignment", self.unassigned.pk), {
            "assignee_id": self.other.pk,
        }, secure=True, **origin).status_code, 403)
        self.unassigned.refresh_from_db()
        self.assertIsNone(self.unassigned.assigned_to)

    def test_queue_covers_all_summaries_but_links_only_permitted_actions(self):
        self.client.force_login(self.records)
        response = self.client.get(self.url("queue"))
        for item in (self.assigned, self.unassigned, self.foreign):
            self.assertContains(response, item.request_number)
        self.assertContains(response, f'href="{self.url("detail", self.assigned.pk)}"')
        self.assertNotContains(response, self.action(self.unassigned, "start-verification"))
        for item in (self.foreign, self.unassigned):
            self.assertNotContains(response, f'href="{self.url("detail", item.pk)}"')
            self.assertEqual(self.client.get(self.url("detail", item.pk)).status_code, 403)
            self.assertNotContains(response, item.purpose)
        self.assertNotContains(response, self.action(self.foreign, "start-verification"))
        self.assertEqual(self.client.get(self.action(self.foreign, "start-verification")).status_code, 403)
        self.assertEqual(self.client.post(self.action(self.foreign, "start-verification")).status_code, 403)
        claim_form = self.client.get(self.action(self.unassigned, "start-verification"))
        self.assertEqual(claim_form.status_code, 403)
        self.unassigned.refresh_from_db()
        self.assertIsNone(self.unassigned.assigned_to_id)

    def test_queue_filters_paginate_and_keep_search_and_assignment(self):
        self.client.force_login(self.records)
        local_day_start = datetime(2026, 11, 19, 16, tzinfo=timezone.utc)
        DocumentRequest.objects.filter(pk=self.assigned.pk).update(submitted_at=local_day_start)
        DocumentRequest.objects.filter(pk=self.foreign.pk).update(submitted_at=local_day_start - timedelta(microseconds=1))
        DocumentRequest.objects.bulk_create([
            DocumentRequest(
                request_number=f"DR-2026-{950000 + index}", student=self.student,
                document_type=self.document_type, assigned_to=self.records, status=Status.SUBMITTED,
                purpose="Pagination fixture", copies=1, submitted_at=local_day_start,
            ) for index in range(21)
        ])
        filters = {
            "search": "Fake Student", "assigned": "me", "status": Status.SUBMITTED,
            "document_type": self.document_type.pk, "submitted_from": "2026-11-20",
            "submitted_to": "2026-11-20",
        }
        first = self.client.get(self.url("queue"), filters)
        self.assertContains(first, "22 matching requests")
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(first, "assigned=me")
        self.assertContains(first, "page=2")
        self.assertEqual(len(first.context["page"].object_list), 20)
        self.assertNotContains(first, self.assigned.request_number)
        second = self.client.get(self.url("queue"), {**filters, "page": 2})
        self.assertContains(second, self.assigned.request_number)
        self.assertEqual(len(second.context["page"].object_list), 2)
        boundary = self.client.get(self.url("queue"), {
            "search": self.foreign.request_number, "submitted_from": "2026-11-20",
        })
        self.assertContains(boundary, "No requests match these filters.")
        invalid = self.client.get(self.url("queue"), {
            "submitted_from": "2026-11-21", "submitted_to": "2026-11-20",
        })
        self.assertContains(invalid, "End date must be on or after the start date.", status_code=400)

    def test_initial_assignment_is_admin_only_and_appends_event_without_notification(self):
        url = self.url("assignment", self.unassigned.pk)
        self.client.force_login(self.records)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {"assignee_id": self.other.pk}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url("detail", self.unassigned.pk)), url)
        self.assertContains(self.client.get(url), self.other.username)
        for bad_assignee in (self.student, self.inactive):
            self.assertEqual(self.client.post(url, {"assignee_id": bad_assignee.pk}).status_code, 400)
        self.assertRedirects(self.client.post(url, {"assignee_id": self.other.pk}), self.url("detail", self.unassigned.pk))
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.assigned_to, self.other)
        self.assertTrue(self.unassigned.events.filter(event_type=RequestEvent.EventType.ASSIGNED, actor=self.admin).exists())
        self.assertFalse(Notification.objects.filter(request=self.unassigned, recipient=self.other).exists())
        self.assertEqual(self.client.get(url).status_code, 400)

    def test_full_workflow_creates_release_history_and_notifications_and_locks_closed_request(self):
        self.client.force_login(self.records)
        item = self.assigned
        detail = self.url("detail", item.pk)
        start = self.action(item, "start-verification")
        confirm = self.action(item, "confirm-complete")
        ready = self.action(item, "mark-ready")
        release = self.action(item, "release")
        self.assertRedirects(self.client.post(start, {"note": "Fake review started."}), detail)
        self.assertContains(self.client.get(detail), "Fake Officer")
        self.assertEqual(self.client.post(start).status_code, 409)
        self.assertEqual(self.client.post(confirm).status_code, 400)
        self.assertRedirects(self.client.post(confirm, {"completeness_confirmed": "on"}), detail)
        self.assertContains(self.client.get(ready), self.document_type.default_release_instructions)
        self.assertEqual(self.client.post(ready, {"release_instructions": " "}).status_code, 400)
        self.assertRedirects(self.client.post(ready, {"release_instructions": "Collect at the fake counter."}), detail)

        release_data = {
            "recipient_name": "Fake Representative",
            "delivery_method": "Release through an authorized representative",
        }
        self.assertRedirects(self.client.post(release, release_data), detail)
        self.assertEqual(item.events.count(), 5)
        self.assertEqual(Notification.objects.filter(request=item, recipient=self.student).count(), 5)
        item.refresh_from_db()
        self.assertEqual(item.status, Status.RELEASED)
        self.assertEqual(item.assigned_to, self.records)
        self.assertEqual(item.release_record.released_by, self.records)
        self.assertEqual(item.release_record.released_at, item.released_at)
        response = self.client.get(detail)
        self.assertContains(response, "Fake Representative")
        self.assertContains(response, "Release through an authorized representative")
        self.assertNotContains(response, release)
        self.assertEqual(self.client.post(release, release_data).status_code, 409)
        self.client.force_login(self.admin)
        assignment = self.url("assignment", item.pk)
        self.assertNotContains(self.client.get(detail), assignment)
        self.assertEqual(self.client.post(assignment, {"assignee_id": self.other.pk}).status_code, 400)

    def test_rejection_requires_no_reason_and_is_visible_as_status(self):
        self.client.force_login(self.records)
        item = self.assigned
        self.client.post(self.action(item, "start-verification"))
        reject = self.action(item, "reject")
        self.assertContains(self.client.get(self.url("detail", item.pk)), reject)
        self.assertRedirects(self.client.post(reject), self.url("detail", item.pk))
        self.assertContains(self.client.get(self.url("detail", item.pk)), "Rejected")
        self.assertEqual(self.client.post(self.action(item, "start-verification")).status_code, 409)
        self.assertTrue(Notification.objects.filter(request=item, recipient=self.student, title="Request Rejected").exists())

    def test_attachment_is_available_only_to_assignee_and_admin(self):
        field = RequestAttachment._meta.get_field("file")
        payload = b"%PDF-1.4\nFake console proof\n%%EOF"
        with patch.object(field, "storage", InMemoryStorage()):
            attachment = RequestAttachment.objects.create(
                request=self.assigned, file=ContentFile(payload, name="fake-proof.pdf"),
                original_name="fake-proof.pdf", content_type="application/pdf", size=len(payload),
            )
            url = self.url("attachment", self.assigned.pk, attachment.pk)
            for user in (self.other, self.student):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, 403)
            for user in (self.records, self.admin):
                self.client.force_login(user)
                self.assertContains(self.client.get(self.url("detail", self.assigned.pk)), url)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Content-Disposition"], 'attachment; filename="fake-proof.pdf"')
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertEqual(b"".join(response.streaming_content), payload)
                self.assertEqual(self.client.get(self.url("attachment", self.foreign.pk, attachment.pk)).status_code, 404)

    def test_dashboard_and_reports_match_hand_computed_fixture(self):
        self.client.force_login(self.records)
        start = datetime(2026, 11, 10, 1, tzinfo=timezone.utc)
        DocumentRequest.objects.filter(pk=self.assigned.pk).update(
            status=Status.RELEASED, submitted_at=start, released_at=start + timedelta(hours=24),
        )
        DocumentRequest.objects.filter(pk=self.foreign.pk).update(
            status=Status.REJECTED, submitted_at=start,
        )
        DocumentRequest.objects.filter(pk=self.unassigned.pk).update(submitted_at=start - timedelta(days=1))
        dashboard = self.client.get(self.url("dashboard"))
        self.assertContains(dashboard, "3 total · 1 pending")
        self.assertContains(dashboard, "24.00 hours")
        self.assertEqual(dashboard.context["assigned_count"], 1)
        self.assertEqual([item.pk for item, _ in dashboard.context["oldest_pending"]], [self.unassigned.pk])

        self.client.force_login(self.admin)
        reports = self.client.get(self.url("reports"), {
            "date_from": "2026-11-09", "date_to": "2026-11-11", "group_by": "week",
        })
        self.assertContains(reports, "3 submitted in range.")
        self.assertContains(reports, "1 released in range.")
        self.assertContains(reports, "1 completed in range.")
        self.assertContains(reports, self.document_type.name)
        self.assertEqual(reports.context["volume"]["groups"][0]["request_count"], 3)
        empty = self.client.get(self.url("reports"), {
            "date_from": "2026-01-01", "date_to": "2026-01-31", "group_by": "month",
        })
        self.assertContains(empty, "No completions in this range.")
        invalid = self.client.get(self.url("reports"), {"date_from": "not-a-date", "group_by": "year"})
        self.assertEqual(invalid.status_code, 400)
