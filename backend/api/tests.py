from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from .exceptions import api_exception_handler


class ApiDocumentationTests(SimpleTestCase):
    def test_openapi_schema_is_available(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, 200)

    def test_swagger_ui_is_available(self):
        response = self.client.get(reverse("api-docs"))

        self.assertEqual(response.status_code, 200)


class ApiErrorFormatTests(SimpleTestCase):
    def test_validation_error_uses_standard_envelope(self):
        response = api_exception_handler(
            ValidationError({"purpose": ["This field is required."]}),
            {},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_error")
        self.assertIn("purpose", response.data["error"]["details"])

    def test_authentication_error_uses_standard_envelope(self):
        response = api_exception_handler(AuthenticationFailed(), {})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"]["code"], "unauthenticated")
