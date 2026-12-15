from django.core.files.uploadhandler import FileUploadHandler
from rest_framework.exceptions import ValidationError

from .constants import MAX_ATTACHMENTS, MAX_ATTACHMENT_SIZE, MAX_TOTAL_ATTACHMENT_SIZE


class AttachmentLimitUploadHandler(FileUploadHandler):
    """Reject oversized multipart batches before they consume unbounded storage."""

    def __init__(self, request=None):
        super().__init__(request)
        self.file_count = 0
        self.current_file_size = 0
        self.total_file_size = 0

    def new_file(self, *args, **kwargs):
        super().new_file(*args, **kwargs)
        self.file_count += 1
        self.current_file_size = 0
        if self.file_count > MAX_ATTACHMENTS:
            raise ValidationError(
                {"files": f"A request may contain at most {MAX_ATTACHMENTS} files."}
            )

    def receive_data_chunk(self, raw_data, start):
        self.current_file_size += len(raw_data)
        self.total_file_size += len(raw_data)
        if self.current_file_size > MAX_ATTACHMENT_SIZE:
            raise ValidationError(
                {"files": f"Each file must be no larger than {MAX_ATTACHMENT_SIZE // (1024 * 1024)} MB."}
            )
        if self.total_file_size > MAX_TOTAL_ATTACHMENT_SIZE:
            raise ValidationError(
                {"files": f"Files must total no more than {MAX_TOTAL_ATTACHMENT_SIZE // (1024 * 1024)} MB."}
            )
        return raw_data

    def file_complete(self, file_size):
        return None
