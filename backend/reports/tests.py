from datetime import datetime, timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from catalog.models import DocumentType
from docrequests.models import DocumentRequest


MANILA = ZoneInfo("Asia/Manila")


@override_settings(TIME_ZONE="Asia/Manila")
class ReportApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="2026-REPORTS",
            password="TemporaryPass123!",
            role=User.Role.STUDENT,
        )
        cls.records_user = User.objects.create_user(
            username="reports.records",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
        )
        cls.admin_user = User.objects.create_user(
            username="reports.admin",
            password="TemporaryPass123!",
            role=User.Role.ADMIN,
        )
        cls.inactive_records_user = User.objects.create_user(
            username="reports.inactive",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
            is_active=False,
        )
        cls.document_type_a = DocumentType.objects.create(
            code="RPT-A",
            name="Report Type A",
        )
        cls.document_type_b = DocumentType.objects.create(
            code="RPT-B",
            name="Report Type B",
        )

        pending_specs = (
            (cls.document_type_a, DocumentRequest.Status.SUBMITTED, datetime(2026, 11, 30, 0, tzinfo=MANILA)),
            (cls.document_type_b, DocumentRequest.Status.UNDER_VERIFICATION, datetime(2026, 11, 29, 0, tzinfo=MANILA)),
            (cls.document_type_a, DocumentRequest.Status.FOR_PROCESSING, datetime(2026, 11, 27, 12, tzinfo=MANILA)),
            (cls.document_type_b, DocumentRequest.Status.READY_FOR_RELEASE, datetime(2026, 11, 23, 12, tzinfo=MANILA)),
        )
        for document_type, request_status, submitted_at in pending_specs:
            cls.create_request(
                document_type=document_type,
                request_status=request_status,
                submitted_at=submitted_at,
            )

        released_specs = (
            (cls.document_type_a, datetime(2026, 11, 1, 0, tzinfo=MANILA), 12),
            (cls.document_type_b, datetime(2026, 11, 10, 0, tzinfo=MANILA), 36),
            (cls.document_type_a, datetime(2026, 10, 31, 0, tzinfo=MANILA), 24),
            (cls.document_type_a, datetime(2026, 10, 29, 0, tzinfo=MANILA), 84),
            (cls.document_type_b, datetime(2026, 10, 30, 0, tzinfo=MANILA), 60),
        )
        for document_type, submitted_at, turnaround_hours in released_specs:
            cls.create_request(
                document_type=document_type,
                request_status=DocumentRequest.Status.RELEASED,
                submitted_at=submitted_at,
                released_at=submitted_at + timedelta(hours=turnaround_hours),
            )

        for document_type, submitted_at in (
            (cls.document_type_a, datetime(2026, 11, 15, 9, tzinfo=MANILA)),
            (cls.document_type_b, datetime(2026, 11, 20, 9, tzinfo=MANILA)),
        ):
            cls.create_request(
                document_type=document_type,
                request_status=DocumentRequest.Status.REJECTED,
                submitted_at=submitted_at,
            )

    @classmethod
    def create_request(
        cls,
        *,
        document_type,
        request_status,
        submitted_at,
        released_at=None,
    ):
        sequence = DocumentRequest.objects.count() + 900001
        return DocumentRequest.objects.create(
            request_number=f"DR-2026-{sequence:06d}",
            student=cls.student,
            document_type=document_type,
            copies=1,
            purpose="Fixed report dataset",
            status=request_status,
            submitted_at=submitted_at,
            released_at=released_at,
        )

    def get_as(self, user, path, params=None):
        self.client.force_authenticate(user)
        return self.client.get(path, params or {})

    def test_fixed_dataset_matches_hand_computed_reports(self):
        queue = self.get_as(self.records_user, "/api/v1/reports/queue/")

        self.assertEqual(queue.status_code, status.HTTP_200_OK)
        self.assertEqual(queue.data["total_count"], 11)
        self.assertEqual(queue.data["pending_count"], 4)
        self.assertEqual(
            queue.data["status_counts"],
            {
                "SUBMITTED": 1,
                "UNDER_VERIFICATION": 1,
                "FOR_PROCESSING": 1,
                "READY_FOR_RELEASE": 1,
                "RELEASED": 5,
                "REJECTED": 2,
            },
        )

        volume = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {"from": "2026-11-01", "to": "2026-11-30", "group_by": "month"},
        )
        self.assertEqual(volume.status_code, status.HTTP_200_OK)
        self.assertEqual(volume.data["total_count"], 8)
        self.assertEqual(
            [
                (
                    group["period_start"],
                    group["document_type"]["code"],
                    group["request_count"],
                )
                for group in volume.data["groups"]
            ],
            [("2026-11-01", "RPT-A", 4), ("2026-11-01", "RPT-B", 4)],
        )

        turnaround = self.get_as(
            self.records_user,
            "/api/v1/reports/turnaround/",
            {"from": "2026-11-01", "to": "2026-11-30"},
        )
        self.assertEqual(turnaround.status_code, status.HTTP_200_OK)
        self.assertEqual(turnaround.data["unit"], "hours")
        self.assertEqual(turnaround.data["released_count"], 5)
        self.assertEqual(
            [
                (
                    group["document_type"]["code"],
                    group["request_count"],
                    group["average_hours"],
                )
                for group in turnaround.data["groups"]
            ],
            [("RPT-A", 3, 40.0), ("RPT-B", 2, 48.0)],
        )

        completions = self.get_as(
            self.records_user,
            "/api/v1/reports/completions/",
            {"from": "2026-11-01", "to": "2026-11-30"},
        )
        self.assertEqual(completions.status_code, status.HTTP_200_OK)
        self.assertEqual(completions.data["completed_count"], 5)
        self.assertEqual(
            [
                (
                    group["completion_date"],
                    group["document_type"]["code"],
                    group["completed_count"],
                )
                for group in completions.data["groups"]
            ],
            [
                ("2026-11-01", "RPT-A", 3),
                ("2026-11-01", "RPT-B", 1),
                ("2026-11-11", "RPT-B", 1),
            ],
        )

    def test_volume_supports_day_week_and_month_with_monday_weeks(self):
        common_params = {"from": "2026-11-01", "to": "2026-11-30"}

        for group_by in ("day", "week", "month"):
            with self.subTest(group_by=group_by):
                response = self.get_as(
                    self.admin_user,
                    "/api/v1/reports/volume/",
                    {**common_params, "group_by": group_by},
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["total_count"], 8)
                self.assertTrue(response.data["groups"])

        weekly = self.get_as(
            self.admin_user,
            "/api/v1/reports/volume/",
            {**common_params, "group_by": "week"},
        )
        period_starts = {
            datetime.fromisoformat(group["period_start"]).date()
            for group in weekly.data["groups"]
        }
        self.assertIn(datetime(2026, 10, 26).date(), period_starts)
        self.assertTrue(all(period.weekday() == 0 for period in period_starts))

    def test_volume_uses_inclusive_manila_day_boundaries(self):
        boundary_type = DocumentType.objects.create(
            code="RPT-C",
            name="Report Type C",
        )
        for submitted_at in (
            datetime(2026, 10, 31, 15, 59, 59, 999999, tzinfo=datetime_timezone.utc),
            datetime(2026, 10, 31, 16, 0, tzinfo=datetime_timezone.utc),
            datetime(2026, 11, 1, 23, 59, 59, 999999, tzinfo=MANILA),
        ):
            self.create_request(
                document_type=boundary_type,
                request_status=DocumentRequest.Status.SUBMITTED,
                submitted_at=submitted_at,
            )

        october = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {"from": "2026-10-31", "to": "2026-10-31", "group_by": "day"},
        )
        november = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {"from": "2026-11-01", "to": "2026-11-01", "group_by": "day"},
        )

        october_boundary_group = next(
            group
            for group in october.data["groups"]
            if group["document_type"]["code"] == "RPT-C"
        )
        november_boundary_group = next(
            group
            for group in november.data["groups"]
            if group["document_type"]["code"] == "RPT-C"
        )
        self.assertEqual(october_boundary_group["request_count"], 1)
        self.assertEqual(november_boundary_group["request_count"], 2)

    def test_turnaround_excludes_non_released_rows_with_release_times(self):
        self.create_request(
            document_type=self.document_type_a,
            request_status=DocumentRequest.Status.FOR_PROCESSING,
            submitted_at=datetime(2026, 10, 31, 0, tzinfo=MANILA),
            released_at=datetime(2026, 11, 2, 0, tzinfo=MANILA),
        )

        response = self.get_as(
            self.records_user,
            "/api/v1/reports/turnaround/",
            {"from": "2026-11-01", "to": "2026-11-30"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["released_count"], 5)
        self.assertEqual(
            [group["request_count"] for group in response.data["groups"]],
            [3, 2],
        )

    def test_empty_date_range_is_sparse(self):
        params = {"from": "2025-01-01", "to": "2025-01-31"}

        volume = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {**params, "group_by": "day"},
        )
        turnaround = self.get_as(
            self.records_user,
            "/api/v1/reports/turnaround/",
            params,
        )
        completions = self.get_as(
            self.records_user,
            "/api/v1/reports/completions/",
            params,
        )

        self.assertEqual(volume.data["total_count"], 0)
        self.assertEqual(volume.data["groups"], [])
        self.assertEqual(turnaround.data["released_count"], 0)
        self.assertEqual(turnaround.data["groups"], [])
        self.assertEqual(completions.data["completed_count"], 0)
        self.assertEqual(completions.data["groups"], [])

    def test_date_filters_are_required_inclusive_and_have_no_range_cap(self):
        missing = self.get_as(
            self.records_user,
            "/api/v1/reports/completions/",
        )
        wide_range = self.get_as(
            self.records_user,
            "/api/v1/reports/completions/",
            {"from": "1900-01-01", "to": "2100-12-31"},
        )
        single_day = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {"from": "2026-11-30", "to": "2026-11-30", "group_by": "day"},
        )

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(set(missing.data["error"]["details"]), {"from", "to"})
        self.assertEqual(wide_range.status_code, status.HTTP_200_OK)
        self.assertEqual(wide_range.data["completed_count"], 5)
        self.assertEqual(single_day.status_code, status.HTTP_200_OK)
        self.assertEqual(single_day.data["total_count"], 1)

    def test_invalid_and_unknown_filters_return_validation_errors(self):
        reversed_range = self.get_as(
            self.records_user,
            "/api/v1/reports/completions/",
            {"from": "2026-11-30", "to": "2026-11-01"},
        )
        invalid_group = self.get_as(
            self.records_user,
            "/api/v1/reports/volume/",
            {"from": "2026-11-01", "to": "2026-11-30", "group_by": "year"},
        )
        unknown = self.get_as(
            self.records_user,
            "/api/v1/reports/queue/",
            {"page": "1"},
        )

        self.assertEqual(reversed_range.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("to", reversed_range.data["error"]["details"])
        self.assertEqual(invalid_group.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group_by", invalid_group.data["error"]["details"])
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("page", unknown.data["error"]["details"])

    def test_removed_rejection_report_route_is_not_available(self):
        response = self.get_as(
            self.records_user,
            "/api/v1/reports/rejections/",
            {"from": "2026-11-01", "to": "2026-11-30"},
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_only_active_records_personnel_and_administrators_can_access_reports(self):
        endpoints = (
            ("/api/v1/reports/queue/", {}),
            (
                "/api/v1/reports/volume/",
                {"from": "2026-11-01", "to": "2026-11-30", "group_by": "day"},
            ),
            (
                "/api/v1/reports/turnaround/",
                {"from": "2026-11-01", "to": "2026-11-30"},
            ),
            (
                "/api/v1/reports/completions/",
                {"from": "2026-11-01", "to": "2026-11-30"},
            ),
        )

        for path, params in endpoints:
            for user in (self.records_user, self.admin_user):
                with self.subTest(path=path, role=user.role):
                    response = self.get_as(user, path, params)
                    self.assertEqual(response.status_code, status.HTTP_200_OK)
            for user, expected_status in (
                (self.student, status.HTTP_403_FORBIDDEN),
                (self.inactive_records_user, status.HTTP_403_FORBIDDEN),
                (None, status.HTTP_401_UNAUTHORIZED),
            ):
                with self.subTest(path=path, user=getattr(user, "username", None)):
                    response = self.get_as(user, path, params)
                    self.assertEqual(response.status_code, expected_status)
