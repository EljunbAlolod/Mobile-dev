from unittest.mock import patch

from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile, User
from catalog.models import DocumentRequirement, DocumentType

from .constants import MAX_ATTACHMENT_SIZE, MAX_TOTAL_ATTACHMENT_SIZE
from .models import (
    DocumentRequest,
    RequestAttachment,
    RequestCounter,
    RequestEvent,
)
from .services import create_document_request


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


def pdf_content(size=None):
    prefix = b"%PDF-1.4\n"
    suffix = b"\n%%EOF"
    if size is None:
        return prefix + b"S5 attachment" + suffix
    return prefix + (b"0" * (size - len(prefix) - len(suffix))) + suffix


def jpeg_content():
    return b"\xff\xd8\xff\xe0S5 attachment\xff\xd9"


def png_content():
    return (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR"
        + (b"0" * 17)
        + b"\x00\x00\x00\x00IEND0000"
    )


def upload(name="school-id.pdf", content=None, content_type="text/plain"):
    return SimpleUploadedFile(
        name,
        content if content is not None else pdf_content(),
        content_type=content_type,
    )


class PrivateStorageMixin:
    def setUp(self):
        super().setUp()
        self.file_field = RequestAttachment._meta.get_field("file")
        self.original_storage = self.file_field.storage
        self.storage = InMemoryStorage()
        self.file_field.storage = self.storage

    def tearDown(self):
        self.file_field.storage = self.original_storage
        super().tearDown()


@override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=6 * 1024 * 1024)
class AttachmentSubmissionTests(PrivateStorageMixin, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-ATTACHMENTS")
        cls.document_type = DocumentType.objects.create(
            code="ATTACH",
            name="Attachment Test Document",
            guidelines="Upload the required evidence.",
            max_copies=5,
        )
        cls.required = DocumentRequirement.objects.create(
            document_type=cls.document_type,
            label="Valid school ID",
            requires_upload=True,
            sort_order=1,
        )
        cls.optional = DocumentRequirement.objects.create(
            document_type=cls.document_type,
            label="Optional supporting evidence",
            requires_upload=False,
            sort_order=2,
        )

    def payload(self, files=None, requirement_ids=None, **overrides):
        data = {
            "document_type": self.document_type.pk,
            "copies": 1,
            "purpose": "Attachment verification",
        }
        if files is not None:
            data["files"] = files
        if requirement_ids is not None:
            data["file_requirements"] = requirement_ids
        data.update(overrides)
        return data

    def submit(self, files=None, requirement_ids=None, **overrides):
        self.client.force_authenticate(self.student)
        return self.client.post(
            "/api/v1/requests/",
            self.payload(files, requirement_ids, **overrides),
            format="multipart",
        )

    def test_approved_formats_are_detected_from_content_and_stored_privately(self):
        files = [
            upload("identity.PDF", content_type="image/png"),
            upload("front.jpg", jpeg_content(), "application/pdf"),
            upload("back.jpeg", jpeg_content(), "text/plain"),
            upload("clearance.png", png_content(), "application/octet-stream"),
        ]

        response = self.submit(files, [str(self.required.pk)] * len(files))

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data["attachments"]), 4)
        self.assertEqual(
            {item["content_type"] for item in response.data["attachments"]},
            {"application/pdf", "image/jpeg", "image/png"},
        )
        attachment = RequestAttachment.objects.get(original_name="identity.PDF")
        self.assertNotIn(attachment.original_name, attachment.file.name)
        self.assertTrue(attachment.file.name.startswith("request-attachments/"))
        with self.assertRaises(ValueError):
            self.original_storage.url(attachment.file.name)
        self.assertNotIn("file", response.data["attachments"][0])
        self.assertNotIn("url", response.data["attachments"][0])

    def test_each_required_requirement_must_have_an_associated_upload(self):
        second_required = DocumentRequirement.objects.create(
            document_type=self.document_type,
            label="Signed clearance",
            requires_upload=True,
            sort_order=3,
        )

        response = self.submit(
            [upload()],
            [str(self.required.pk)],
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Signed clearance", str(response.data["error"]["details"]["files"]))
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestAttachment.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

        successful = self.submit(
            [upload("id.pdf"), upload("clearance.pdf")],
            [str(self.required.pk), str(second_required.pk)],
        )
        self.assertEqual(successful.status_code, status.HTTP_201_CREATED)

    def test_missing_upload_names_the_required_requirement(self):
        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Valid school ID", str(response.data["error"]["details"]["files"]))
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

    def test_optional_and_unassociated_files_are_supported(self):
        response = self.submit(
            [upload("required.pdf"), upload("unassociated.pdf")],
            [str(self.required.pk), ""],
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        attachments = RequestAttachment.objects.order_by("id")
        self.assertEqual(attachments[0].requirement, self.required)
        self.assertIsNone(attachments[1].requirement)

    def test_file_and_requirement_lists_must_align_and_match_the_document_type(self):
        mismatch = self.submit([upload()], [])
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file_requirements", mismatch.data["error"]["details"])

        other_type = DocumentType.objects.create(code="OTHER", name="Other document")
        foreign_requirement = DocumentRequirement.objects.create(
            document_type=other_type,
            label="Foreign requirement",
        )
        foreign = self.submit([upload()], [str(foreign_requirement.pk)])
        self.assertEqual(foreign.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file_requirements", foreign.data["error"]["details"])
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

    def test_invalid_extension_or_content_saves_nothing(self):
        invalid_files = (
            upload("malware.exe"),
            upload("renamed.jpg", pdf_content()),
            upload("truncated.png", b"\x89PNG\r\n\x1a\n"),
        )
        for invalid_file in invalid_files:
            with self.subTest(name=invalid_file.name):
                response = self.submit(
                    [invalid_file],
                    [str(self.required.pk)],
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("files", response.data["error"]["details"])

        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestAttachment.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())

    def test_five_files_and_exact_size_limit_are_accepted_but_excess_is_atomic(self):
        exact_limit = self.submit(
            [upload("limit.pdf", pdf_content(MAX_ATTACHMENT_SIZE))],
            [str(self.required.pk)],
        )
        self.assertEqual(exact_limit.status_code, status.HTTP_201_CREATED)

        five_files = [upload(f"file-{number}.pdf") for number in range(5)]
        accepted = self.submit(five_files, [str(self.required.pk)] * 5)
        self.assertEqual(accepted.status_code, status.HTTP_201_CREATED)

        oversized = self.submit(
            [upload("oversized.pdf", pdf_content(MAX_ATTACHMENT_SIZE + 1))],
            [str(self.required.pk)],
        )
        too_many = self.submit(
            [upload(f"extra-{number}.pdf") for number in range(6)],
            [str(self.required.pk)] * 6,
        )
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(DocumentRequest.objects.count(), 2)
        self.assertEqual(RequestAttachment.objects.count(), 6)
        self.assertEqual(RequestCounter.objects.get().last_number, 2)

    def test_cumulative_size_limit_is_enforced_atomically(self):
        # Each file is under the per-file cap, but together they exceed the
        # cumulative cap that keeps requests under Vercel's 4.5 MB body limit.
        half = MAX_TOTAL_ATTACHMENT_SIZE // 2 + 1
        response = self.submit(
            [
                upload("first.pdf", pdf_content(half)),
                upload("second.pdf", pdf_content(half)),
            ],
            [str(self.required.pk)] * 2,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("files", response.data["error"]["details"])
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestAttachment.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())


class AttachmentDownloadTests(PrivateStorageMixin, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-DOWNLOAD")
        cls.other_student = create_student("2026-DOWNLOAD-OTHER")
        cls.records_user = create_staff("download.records")
        cls.other_records_user = create_staff("download.other")
        cls.admin_user = create_staff("download.admin", User.Role.ADMIN)
        cls.document_type = DocumentType.objects.create(
            code="DOWNLOAD",
            name="Download Test Document",
        )

    def setUp(self):
        super().setUp()
        self.document_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Download access test",
            files=[upload("private.pdf")],
            file_requirement_ids=[""],
        )
        self.attachment = self.document_request.attachments.get()
        self.path = (
            f"/api/v1/requests/{self.document_request.pk}/attachments/"
            f"{self.attachment.pk}/download/"
        )

    def get_as(self, user):
        self.client.force_authenticate(user)
        return self.client.get(self.path)

    def test_owner_assignee_and_admin_download_with_original_filename(self):
        owner = self.get_as(self.student)
        self.assertEqual(owner.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(owner.streaming_content), pdf_content())
        self.assertEqual(owner["Content-Type"], "application/pdf")
        self.assertIn("private.pdf", owner["Content-Disposition"])
        self.assertEqual(owner["Cache-Control"], "private, no-store")

        self.document_request.assigned_to = self.records_user
        self.document_request.save(update_fields=("assigned_to", "updated_at"))
        for user in (self.records_user, self.admin_user):
            with self.subTest(role=user.role):
                response = self.get_as(user)
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_download_denies_every_unauthorized_visibility_case(self):
        other_student = self.get_as(self.other_student)
        unassigned_records = self.get_as(self.records_user)
        anonymous = self.get_as(None)

        self.document_request.assigned_to = self.records_user
        self.document_request.save(update_fields=("assigned_to", "updated_at"))
        wrong_assignee = self.get_as(self.other_records_user)

        self.assertEqual(other_student.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(unassigned_records.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(wrong_assignee.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_attachment_must_belong_to_request_in_the_url(self):
        other_request = create_document_request(
            student=self.student,
            document_type=self.document_type,
            copies=1,
            purpose="Different request",
        )
        self.client.force_authenticate(self.student)

        response = self.client.get(
            f"/api/v1/requests/{other_request.pk}/attachments/"
            f"{self.attachment.pk}/download/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_private_file_returns_not_found(self):
        self.attachment.file.storage.delete(self.attachment.file.name)

        response = self.get_as(self.student)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class AttachmentAtomicityTests(PrivateStorageMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_student("2026-ATTACHMENT-ATOMIC")
        cls.document_type = DocumentType.objects.create(
            code="ATTACH-ATOMIC",
            name="Attachment Atomicity Test",
        )

    def test_event_failure_rolls_back_database_and_removes_private_file(self):
        saved_names = []
        original_save = self.storage.save

        def tracked_save(name, content, max_length=None):
            saved_name = original_save(name, content, max_length=max_length)
            saved_names.append(saved_name)
            return saved_name

        with (
            patch.object(self.storage, "save", side_effect=tracked_save),
            patch(
                "docrequests.services.RequestEvent.objects.create",
                side_effect=RuntimeError("event write failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="Atomic attachment request",
                files=[upload()],
                file_requirement_ids=[""],
            )

        self.assertTrue(saved_names)
        self.assertTrue(all(not self.storage.exists(name) for name in saved_names))
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestAttachment.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())
        self.assertFalse(RequestEvent.objects.exists())

    def test_partial_storage_failure_removes_the_preallocated_path(self):
        written_names = []
        original_save = self.storage.save

        def fail_after_write(name, content, max_length=None):
            written_names.append(
                original_save(name, content, max_length=max_length)
            )
            raise OSError("simulated storage failure")

        with (
            patch.object(self.storage, "save", side_effect=fail_after_write),
            self.assertRaises(OSError),
        ):
            create_document_request(
                student=self.student,
                document_type=self.document_type,
                copies=1,
                purpose="Partial storage failure",
                files=[upload()],
                file_requirement_ids=[""],
            )

        self.assertTrue(written_names)
        self.assertTrue(all(not self.storage.exists(name) for name in written_names))
        self.assertFalse(DocumentRequest.objects.exists())
        self.assertFalse(RequestAttachment.objects.exists())
        self.assertFalse(RequestCounter.objects.exists())
