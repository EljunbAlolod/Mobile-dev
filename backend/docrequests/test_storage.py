import tempfile

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, override_settings

from .storage import PrivateMediaStorage


class PrivateMediaStorageTests(SimpleTestCase):
    def test_save_accepts_max_length_and_roundtrips(self):
        # Regression test: services.create_document_request calls
        # storage.save(..., max_length=...); the delegating storage must
        # accept and forward that keyword for both backends.
        with tempfile.TemporaryDirectory() as tmp, override_settings(
            PRIVATE_MEDIA_ROOT=tmp,
            PRIVATE_STORAGE_BACKEND="filesystem",
        ):
            storage = PrivateMediaStorage()
            name = storage.save(
                "request-attachments/test.txt",
                ContentFile(b"hello"),
                max_length=255,
            )
            self.assertTrue(storage.exists(name))
            with storage.open(name, "rb") as uploaded:
                self.assertEqual(uploaded.read(), b"hello")
            with self.assertRaises(ValueError):
                storage.url(name)
            storage.delete(name)
            self.assertFalse(storage.exists(name))
