import yaml

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from .exceptions import api_exception_handler


class ApiDocumentationTests(SimpleTestCase):
    def test_openapi_schema_is_available(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, 200)

        schema = yaml.safe_load(response.content)
        expected_paths = {
            "/api/v1/auth/login/",
            "/api/v1/auth/refresh/",
            "/api/v1/auth/logout/",
            "/api/v1/me/",
            "/api/v1/document-types/",
            "/api/v1/document-types/{id}/",
            "/api/v1/requests/",
            "/api/v1/requests/{id}/",
            "/api/v1/requests/{id}/attachments/{attachment_id}/download/",
            "/api/v1/staff/requests/",
            "/api/v1/staff/requests/{id}/",
            "/api/v1/staff/requests/{id}/assign/",
            "/api/v1/staff/requests/{id}/start-verification/",
            "/api/v1/staff/requests/{id}/confirm-complete/",
            "/api/v1/staff/requests/{id}/reject/",
            "/api/v1/staff/requests/{id}/mark-ready/",
            "/api/v1/staff/requests/{id}/release/",
            "/api/v1/notifications/",
            "/api/v1/notifications/{id}/read/",
            "/api/v1/notifications/read-all/",
            "/api/v1/reports/queue/",
            "/api/v1/reports/volume/",
            "/api/v1/reports/turnaround/",
            "/api/v1/reports/completions/",
        }
        self.assertTrue(expected_paths.issubset(schema["paths"]))
        self.assertIn({"jwtAuth": []}, schema["paths"]["/api/v1/me/"]["get"]["security"])
        self.assertIn("401", schema["paths"]["/api/v1/me/"]["get"]["responses"])
        self.assertNotIn("patch", schema["paths"]["/api/v1/me/"])
        catalog_detail = schema["paths"]["/api/v1/document-types/{id}/"]["get"]
        self.assertIn("401", catalog_detail["responses"])
        self.assertIn("404", catalog_detail["responses"])
        catalog_list = schema["paths"]["/api/v1/document-types/"]["get"]
        self.assertIn("404", catalog_list["responses"])
        list_example = catalog_list["responses"]["200"]["content"]["application/json"]
        example_value = next(iter(list_example["examples"].values()))["value"]
        self.assertIsInstance(example_value["results"][0], dict)
        self.assertIn("code", example_value["results"][0])
        request_create = schema["paths"]["/api/v1/requests/"]["post"]
        self.assertIn("201", request_create["responses"])
        self.assertIn("400", request_create["responses"])
        self.assertEqual(
            set(request_create["requestBody"]["content"]),
            {"multipart/form-data"},
        )
        create_schema_reference = request_create["requestBody"]["content"][
            "multipart/form-data"
        ]["schema"]["$ref"]
        create_schema_name = create_schema_reference.rsplit("/", 1)[-1]
        create_properties = schema["components"]["schemas"][create_schema_name][
            "properties"
        ]
        self.assertEqual(create_properties["files"]["type"], "array")
        self.assertEqual(create_properties["files"]["items"]["format"], "binary")
        self.assertEqual(create_properties["file_requirements"]["type"], "array")
        request_list = schema["paths"]["/api/v1/requests/"]["get"]
        self.assertIn("400", request_list["responses"])
        request_detail = schema["paths"]["/api/v1/requests/{id}/"]["get"]
        self.assertIn("404", request_detail["responses"])
        attachment_download = schema["paths"][
            "/api/v1/requests/{id}/attachments/{attachment_id}/download/"
        ]["get"]
        self.assertTrue(
            {"200", "401", "403", "404"}.issubset(attachment_download["responses"])
        )
        self.assertEqual(
            set(attachment_download["responses"]["200"]["content"]),
            {"application/pdf", "image/jpeg", "image/png"},
        )
        workflow_action = schema["paths"][
            "/api/v1/staff/requests/{id}/confirm-complete/"
        ]["post"]
        self.assertIn("409", workflow_action["responses"])
        release_action = schema["paths"][
            "/api/v1/staff/requests/{id}/release/"
        ]["post"]
        release_request_reference = release_action["requestBody"]["content"][
            "application/json"
        ]["schema"]["$ref"]
        release_request_name = release_request_reference.rsplit("/", 1)[-1]
        release_schema = schema["components"]["schemas"][release_request_name]
        self.assertEqual(
            set(release_schema["required"]),
            {"delivery_method", "recipient_name"},
        )
        self.assertEqual(
            release_schema["properties"]["recipient_name"]["maxLength"],
            150,
        )
        self.assertEqual(release_schema["properties"]["delivery_method"]["maxLength"], 150)
        staff_list = schema["paths"]["/api/v1/staff/requests/"]["get"]
        self.assertTrue(
            {"200", "400", "401", "403", "404"}.issubset(
                staff_list["responses"]
            )
        )
        self.assertEqual(
            {parameter["name"] for parameter in staff_list["parameters"]},
            {
                "assigned",
                "document_type",
                "page",
                "search",
                "status",
                "submitted_from",
                "submitted_to",
            },
        )
        staff_detail = schema["paths"]["/api/v1/staff/requests/{id}/"]["get"]
        self.assertTrue(
            {"200", "401", "403", "404"}.issubset(staff_detail["responses"])
        )
        assignment = schema["paths"]["/api/v1/staff/requests/{id}/assign/"][
            "post"
        ]
        self.assertTrue(
            {"200", "400", "401", "403", "404"}.issubset(
                assignment["responses"]
            )
        )
        notification_list = schema["paths"]["/api/v1/notifications/"]["get"]
        self.assertTrue(
            {"200", "400", "401", "404"}.issubset(
                notification_list["responses"]
            )
        )
        self.assertEqual(
            {parameter["name"] for parameter in notification_list["parameters"]},
            {"page", "unread"},
        )
        notification_response_reference = notification_list["responses"]["200"][
            "content"
        ]["application/json"]["schema"]["$ref"]
        notification_response_name = notification_response_reference.rsplit("/", 1)[-1]
        self.assertIn(
            "unread_count",
            schema["components"]["schemas"][notification_response_name]["properties"],
        )
        notification_results = schema["components"]["schemas"][
            notification_response_name
        ]["properties"]["results"]
        self.assertEqual(notification_results["type"], "array")
        self.assertEqual(
            notification_results["items"]["$ref"],
            "#/components/schemas/Notification",
        )
        mark_read = schema["paths"]["/api/v1/notifications/{id}/read/"]["post"]
        self.assertTrue(
            {"200", "401", "404"}.issubset(mark_read["responses"])
        )
        mark_all = schema["paths"]["/api/v1/notifications/read-all/"]["post"]
        self.assertTrue({"204", "401"}.issubset(mark_all["responses"]))
        for path in (
            "/api/v1/reports/queue/",
            "/api/v1/reports/volume/",
            "/api/v1/reports/turnaround/",
            "/api/v1/reports/completions/",
        ):
            report = schema["paths"][path]["get"]
            self.assertTrue(
                {"200", "400", "401", "403"}.issubset(report["responses"])
            )
        self.assertEqual(
            {
                parameter["name"]
                for parameter in schema["paths"]["/api/v1/reports/volume/"]["get"][
                    "parameters"
                ]
            },
            {"from", "to", "group_by"},
        )
        volume_parameters = schema["paths"]["/api/v1/reports/volume/"]["get"][
            "parameters"
        ]
        self.assertTrue(all(parameter["required"] for parameter in volume_parameters))
        for path in (
            "/api/v1/reports/turnaround/",
            "/api/v1/reports/completions/",
        ):
            self.assertEqual(
                {
                    parameter["name"]
                    for parameter in schema["paths"][path]["get"]["parameters"]
                },
                {"from", "to"},
            )
            self.assertTrue(
                all(
                    parameter["required"]
                    for parameter in schema["paths"][path]["get"]["parameters"]
                )
            )
        queue_response_reference = schema["paths"]["/api/v1/reports/queue/"][
            "get"
        ]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        queue_schema = schema["components"]["schemas"][
            queue_response_reference.rsplit("/", 1)[-1]
        ]
        status_counts_reference = queue_schema["properties"]["status_counts"]["$ref"]
        status_counts_schema = schema["components"]["schemas"][
            status_counts_reference.rsplit("/", 1)[-1]
        ]
        expected_statuses = {
            "SUBMITTED",
            "UNDER_VERIFICATION",
            "FOR_PROCESSING",
            "READY_FOR_RELEASE",
            "RELEASED",
            "REJECTED",
        }
        self.assertEqual(set(status_counts_schema["properties"]), expected_statuses)
        self.assertEqual(set(status_counts_schema["required"]), expected_statuses)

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
