import io
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .views import APK_OBJECT_KEY, GUIDE_OBJECT_KEY


class HealthCheckTests(TestCase):
    def test_health_check_reports_ok(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})

    def test_health_check_rejects_post(self):
        response = self.client.post(reverse("health"))
        self.assertEqual(response.status_code, 405)


class FakeStorage:
    def __init__(self, files):
        self.files = files

    def exists(self, name):
        return name in self.files

    def open(self, name, mode="rb"):
        return io.BytesIO(self.files[name])

    def size(self, name):
        return len(self.files[name])


class AdviserDownloadTests(SimpleTestCase):
    def test_login_page_has_adviser_download_buttons(self):
        response = self.client.get(reverse("webconsole:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("download-apk"))
        self.assertContains(response, reverse("download-guide"))

    @patch(
        "config.views.private_media_storage",
        FakeStorage({APK_OBJECT_KEY: b"fake-apk", GUIDE_OBJECT_KEY: b"fake-docx"}),
    )
    def test_download_apk_streams_attachment(self):
        response = self.client.get(reverse("download-apk"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"fake-apk")
        self.assertIn("student-documents-0.1.0-vercel.apk", response["Content-Disposition"])
        self.assertEqual(response["Content-Length"], str(len(b"fake-apk")))

    @patch("config.views.private_media_storage", FakeStorage({GUIDE_OBJECT_KEY: b"fake-docx"}))
    def test_download_guide_streams_attachment(self):
        response = self.client.get(reverse("download-guide"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"fake-docx")
        self.assertIn("student-documents-adviser-demo-guide.docx", response["Content-Disposition"])

    @patch("config.views.private_media_storage", FakeStorage({}))
    def test_download_missing_object_returns_404(self):
        response = self.client.get(reverse("download-apk"))
        self.assertEqual(response.status_code, 404)
