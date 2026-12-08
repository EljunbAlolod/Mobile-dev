from importlib import import_module

from django.contrib import admin
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User

from .admin import DocumentRequirementInline
from .models import DocumentRequirement, DocumentType


def apply_catalog_seed_data():
    seed_migration = import_module("catalog.migrations.0002_seed_document_types")
    seed_migration.seed_document_types(apps, None)


class CatalogApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        apply_catalog_seed_data()
        cls.student = User.objects.create_user(
            username="2026-CATALOG",
            password="TemporaryPass123!",
            role=User.Role.STUDENT,
        )
        cls.records_user = User.objects.create_user(
            username="catalog.records",
            password="TemporaryPass123!",
            role=User.Role.RECORDS,
        )
        cls.admin_user = User.objects.create_user(
            username="catalog.admin",
            password="TemporaryPass123!",
            role=User.Role.ADMIN,
        )

    def test_catalog_endpoints_require_authentication(self):
        document_type = DocumentType.objects.get(code="COE")

        for path in (
            "/api/v1/document-types/",
            f"/api/v1/document-types/{document_type.pk}/",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertEqual(response.data["error"]["code"], "unauthenticated")

    def test_all_roles_can_list_active_document_types(self):
        for user in (self.student, self.records_user, self.admin_user):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.get("/api/v1/document-types/")
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["count"], 3)
                self.assertEqual(
                    {item["code"] for item in response.data["results"]},
                    {"COE", "COG", "TOR"},
                )

    def test_list_returns_requirements_and_guidelines(self):
        self.client.force_authenticate(self.student)

        response = self.client.get("/api/v1/document-types/")

        certificate = next(item for item in response.data["results"] if item["code"] == "COG")
        self.assertIn("placeholder", certificate["guidelines"].lower())
        self.assertEqual(certificate["max_copies"], 5)
        self.assertEqual(len(certificate["requirements"]), 1)
        self.assertTrue(certificate["requirements"][0]["requires_upload"])

    def test_detail_orders_requirements_by_sort_order_then_id(self):
        document_type = DocumentType.objects.create(
            code="ORDER",
            name="Ordering Test",
            guidelines="Test guidance",
        )
        second = DocumentRequirement.objects.create(
            document_type=document_type,
            label="Second",
            sort_order=2,
        )
        first = DocumentRequirement.objects.create(
            document_type=document_type,
            label="First",
            sort_order=1,
        )
        third = DocumentRequirement.objects.create(
            document_type=document_type,
            label="Third",
            sort_order=2,
        )
        self.client.force_authenticate(self.student)

        response = self.client.get(f"/api/v1/document-types/{document_type.pk}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["requirements"]],
            [first.pk, second.pk, third.pk],
        )

    def test_inactive_document_types_are_hidden_and_return_404(self):
        inactive = DocumentType.objects.create(
            code="INACTIVE",
            name="Inactive Type",
            is_active=False,
        )
        self.client.force_authenticate(self.student)

        list_response = self.client.get("/api/v1/document-types/")
        detail_response = self.client.get(f"/api/v1/document-types/{inactive.pk}/")

        self.assertNotIn(
            inactive.code,
            {item["code"] for item in list_response.data["results"]},
        )
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(detail_response.data["error"]["code"], "not_found")

    def test_unrelated_ordering_parameter_cannot_duplicate_results(self):
        document_type = DocumentType.objects.get(code="COE")
        DocumentRequirement.objects.create(
            document_type=document_type,
            label="Additional requirement",
            sort_order=2,
        )
        self.client.force_authenticate(self.student)

        response = self.client.get("/api/v1/document-types/?ordering=requirements")

        codes = [item["code"] for item in response.data["results"]]
        self.assertEqual(response.data["count"], 3)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(set(codes), {"COE", "COG", "TOR"})

    def test_invalid_page_returns_documented_404_error(self):
        self.client.force_authenticate(self.student)

        response = self.client.get("/api/v1/document-types/?page=invalid")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"]["code"], "not_found")


class CatalogModelAndAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        apply_catalog_seed_data()

    def test_seed_data_contains_approved_placeholder_types(self):
        self.assertEqual(
            set(DocumentType.objects.values_list("code", flat=True)),
            {"COE", "COG", "TOR"},
        )
        for document_type in DocumentType.objects.prefetch_related("requirements"):
            self.assertTrue(document_type.is_active)
            self.assertEqual(document_type.max_copies, 5)
            self.assertIn("placeholder", document_type.guidelines.lower())
            self.assertTrue(document_type.requirements.exists())

    def test_max_copies_must_be_at_least_one(self):
        document_type = DocumentType(
            code="INVALID",
            name="Invalid Copy Limit",
            max_copies=0,
        )

        with self.assertRaises(ValidationError):
            document_type.full_clean()

        with self.assertRaises(IntegrityError), transaction.atomic():
            DocumentType.objects.create(
                code="INVALID-DB",
                name="Invalid Database Copy Limit",
                max_copies=0,
            )

    def test_catalog_models_are_managed_in_admin(self):
        self.assertIn(DocumentType, admin.site._registry)
        self.assertIn(DocumentRequirement, admin.site._registry)
        self.assertIn(DocumentRequirementInline, admin.site._registry[DocumentType].inlines)

    def test_role_administrator_can_open_catalog_admin(self):
        administrator = User.objects.create_user(
            username="catalog-admin-access",
            password="AdminPass123!",
            role=User.Role.ADMIN,
        )
        self.client.force_login(administrator)

        response = self.client.get("/admin/catalog/documenttype/")

        self.assertEqual(response.status_code, 200)
