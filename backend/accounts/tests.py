from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, APITestCase, force_authenticate
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .admin import StudentProfileAdmin, StudentProfileInline
from .models import StudentProfile, User
from .permissions import IsRecordsPersonnelOrAdmin


class StaffOnlyTestView(APIView):
    permission_classes = (IsRecordsPersonnelOrAdmin,)

    def get(self, request):
        return Response({"ok": True})


class AuthenticationApiTests(APITestCase):
    password = "TemporaryPass123!"

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="2026-0001",
            password=cls.password,
            first_name="Test",
            last_name="Student",
            email="student@example.test",
            role=User.Role.STUDENT,
        )
        cls.profile = StudentProfile.objects.create(
            user=cls.student,
            student_number=cls.student.username,
            program="BS Information Technology",
            year_level="4",
            contact_number="09170000000",
        )
        cls.records_user = User.objects.create_user(
            username="records.user",
            password=cls.password,
            role=User.Role.RECORDS,
        )
        cls.other_student = User.objects.create_user(
            username="2026-0002",
            password=cls.password,
            role=User.Role.STUDENT,
        )
        StudentProfile.objects.create(
            user=cls.other_student,
            student_number=cls.other_student.username,
            program="BS Information Technology",
            year_level="3",
        )

    def login(self, user=None, password=None):
        user = user or self.student
        return self.client.post(
            "/api/v1/auth/login/",
            {
                "username": user.username,
                "password": password or self.password,
            },
            format="json",
        )

    def authenticate(self, user=None):
        user = user or self.student
        response = self.login(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response

    def test_login_returns_tokens_and_role_claims(self):
        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], User.Role.STUDENT)
        self.assertNotIn("must_change_password", response.data)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        access = AccessToken(response.data["access"])
        refresh = RefreshToken(response.data["refresh"])
        self.assertEqual(access["role"], User.Role.STUDENT)
        self.assertEqual(access["username"], self.student.username)
        self.assertNotIn("must_change_password", access)
        self.assertEqual(
            timedelta(seconds=access["exp"] - access["iat"]),
            timedelta(minutes=30),
        )
        self.assertEqual(
            timedelta(seconds=refresh["exp"] - refresh["iat"]),
            timedelta(days=7),
        )

    def test_wrong_credentials_return_standard_401_error(self):
        response = self.login(password="WrongPassword123!")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "unauthenticated")

    def test_repeated_failed_logins_do_not_throttle_a_valid_login(self):
        for _ in range(6):
            response = self.login(password="WrongPassword123!")
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.assertEqual(self.login().status_code, status.HTTP_200_OK)

    def test_missing_or_invalid_access_token_returns_401(self):
        protected_calls = (
            ("get", "/api/v1/me/", None),
            ("post", "/api/v1/auth/logout/", {"refresh": "invalid"}),
        )

        for method, path, data in protected_calls:
            with self.subTest(path=path, token="missing"):
                self.client.credentials()
                response = getattr(self.client, method)(path, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertEqual(response.data["error"]["code"], "unauthenticated")

            with self.subTest(path=path, token="invalid"):
                self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
                response = getattr(self.client, method)(path, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertEqual(response.data["error"]["code"], "unauthenticated")

    def test_shortened_test_token_lifetimes_are_applied(self):
        with (
            patch.object(AccessToken, "lifetime", timedelta(seconds=5)),
            patch.object(RefreshToken, "lifetime", timedelta(seconds=10)),
        ):
            response = self.login()
        access = AccessToken(response.data["access"])
        refresh = RefreshToken(response.data["refresh"])

        self.assertEqual(access["exp"] - access["iat"], 5)
        self.assertEqual(refresh["exp"] - refresh["iat"], 10)

    def test_expired_access_and_refresh_tokens_return_401(self):
        expired_access = AccessToken.for_user(self.student)
        expired_access.set_exp(lifetime=timedelta(seconds=-1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired_access}")

        response = self.client.get("/api/v1/me/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "unauthenticated")

        expired_refresh = RefreshToken.for_user(self.student)
        expired_refresh.set_exp(lifetime=timedelta(seconds=-1))
        response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": str(expired_refresh)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "unauthenticated")

    def test_refresh_rotates_and_blacklists_the_previous_token(self):
        login_response = self.login(self.records_user)
        old_refresh = RefreshToken(login_response.data["refresh"])

        response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": str(old_refresh)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertNotEqual(response.data["refresh"], str(old_refresh))
        self.assertTrue(
            BlacklistedToken.objects.filter(token__jti=old_refresh["jti"]).exists()
        )

    def test_inactive_user_cannot_authenticate_or_refresh(self):
        refresh = RefreshToken.for_user(self.student)
        access = refresh.access_token
        User.objects.filter(pk=self.student.pk).update(is_active=False)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.get("/api/v1/me/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials()
        response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": str(refresh)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "unauthenticated")

    def test_logout_blacklists_refresh_token(self):
        login_response = self.authenticate()

        response = self.client.post(
            "/api/v1/auth/logout/",
            {"refresh": login_response.data["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        refresh_response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": login_response.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_cannot_logout_another_users_refresh_token(self):
        other_login = self.login(self.other_student)
        self.authenticate()

        response = self.client.post(
            "/api/v1/auth/logout/",
            {"refresh": other_login.data["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("refresh", response.data["error"]["details"])

    def test_change_password_endpoint_is_removed(self):
        self.authenticate()

        response = self.client.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": self.password,
                "new_password": "PermanentPass456!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(self.password))

    def test_me_returns_read_only_profile(self):
        self.authenticate()

        response = self.client.get("/api/v1/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["student_profile"]["student_number"],
            self.student.username,
        )
        self.assertNotIn("must_change_password", response.data)

        response = self.client.patch(
            "/api/v1/me/",
            {"contact_number": "09990000000"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.contact_number, "09170000000")

    def test_records_user_can_read_me_without_student_profile(self):
        self.authenticate(self.records_user)

        response = self.client.get("/api/v1/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], User.Role.RECORDS)
        self.assertIsNone(response.data["student_profile"])

    def test_student_is_denied_staff_permission(self):
        request = APIRequestFactory().get("/staff-test/")
        force_authenticate(request, user=self.student)

        response = StaffOnlyTestView.as_view()(request)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["error"]["code"], "forbidden")

    def test_records_user_is_allowed_staff_permission(self):
        request = APIRequestFactory().get("/staff-test/")
        force_authenticate(request, user=self.records_user)

        response = StaffOnlyTestView.as_view()(request)

        self.assertEqual(response.status_code, status.HTTP_200_OK)


class StudentProfileModelTests(TestCase):
    def test_admin_does_not_allow_profile_deletion(self):
        self.assertFalse(StudentProfileInline.can_delete)
        self.assertFalse(StudentProfileAdmin(StudentProfile, None).has_delete_permission(None))

    def test_profile_writes_require_student_user_and_matching_username(self):
        records_user = User.objects.create_user(
            username="records.user",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
        )
        wrong_role_profile = StudentProfile(
            user=records_user,
            student_number=records_user.username,
            program="Records Office",
            year_level="N/A",
        )
        with self.assertRaises(ValidationError):
            wrong_role_profile.save()

        student = User.objects.create_user(
            username="2026-0003",
            password="TemporaryPass123!",
            role=User.Role.STUDENT,
        )
        mismatched_profile = StudentProfile(
            user=student,
            student_number="different-number",
            program="BS Information Technology",
            year_level="4",
        )
        with self.assertRaises(ValidationError):
            mismatched_profile.save()

    def test_user_cannot_break_an_existing_profile_relationship(self):
        student = User.objects.create_user(
            username="2026-0004",
            password="TemporaryPass123!",
            role=User.Role.STUDENT,
        )
        StudentProfile.objects.create(
            user=student,
            student_number=student.username,
            program="BS Information Technology",
            year_level="2",
        )

        student.username = "changed-number"
        with self.assertRaises(ValidationError):
            student.save()

        student.refresh_from_db()
        student.role = User.Role.RECORDS
        with self.assertRaises(ValidationError):
            student.save()

    def test_superusers_default_to_admin(self):
        admin = User.objects.create_superuser(
            username="system.admin",
            password="AdminPass123!",
        )

        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_role_controls_django_admin_authority(self):
        administrator = User.objects.create_user(
            username="role.admin",
            password="AdminPass123!",
            role=User.Role.ADMIN,
        )
        records_user = User.objects.create_user(
            username="role.records",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
            is_staff=True,
            is_superuser=True,
        )

        self.assertTrue(administrator.is_staff)
        self.assertTrue(administrator.is_superuser)
        self.assertFalse(records_user.is_staff)
        self.assertFalse(records_user.is_superuser)
