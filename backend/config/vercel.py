"""Settings for Vercel serverless deployment (single Python function).

Differences from config.production, which is otherwise inherited unchanged:
- WSGI only: Vercel prefers ASGI when both entrypoints are configured, and
  this app is synchronous, so ASGI_APPLICATION is disabled here.
- Private attachments use S3-compatible storage (Cloudflare R2) because
  Vercel functions have a read-only, ephemeral filesystem.
"""

import os

os.environ.setdefault("PRIVATE_MEDIA_ROOT", "/tmp/student-documents-private-media")

from .production import *  # noqa: E402,F403

ASGI_APPLICATION = None

PRIVATE_STORAGE_BACKEND = "s3"
# Only satisfies the production absolute-path validation; the S3 backend
# does not write to this directory.
PRIVATE_MEDIA_ROOT = Path("/tmp/student-documents-private-media")

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")  # noqa: F405
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")  # noqa: F405
AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME", "")
AWS_S3_ENDPOINT_URL = os.getenv("AWS_S3_ENDPOINT_URL", "")
AWS_S3_REGION_NAME = os.getenv("AWS_S3_REGION_NAME", "auto")
AWS_DEFAULT_ACL = None
AWS_S3_FILE_OVERWRITE = False
