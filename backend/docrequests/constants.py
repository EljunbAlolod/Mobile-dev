MAX_ATTACHMENTS = 5
# Per-file and cumulative caps. The cumulative cap keeps the whole
# multipart request under Vercel Functions' 4.5 MB request-body limit
# (including multipart overhead) on every deployment target.
MAX_ATTACHMENT_SIZE = 4 * 1024 * 1024
MAX_TOTAL_ATTACHMENT_SIZE = 4 * 1024 * 1024

ALLOWED_ATTACHMENT_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
