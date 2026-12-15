from django.conf import settings
from django.core.files.storage import FileSystemStorage, Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(Storage):
    """Storage for private request attachments.

    The backend is selected by ``settings.PRIVATE_STORAGE_BACKEND``:
    ``"filesystem"`` (default; local development and the Render disk) or
    ``"s3"`` (S3-compatible object storage, e.g. Cloudflare R2 on Vercel,
    configured through the ``AWS_*`` settings in ``config.vercel``).

    The no-argument constructor is deliberate: migration serialization
    stays ``PrivateMediaStorage()`` regardless of the active backend, so
    switching backends never requires a schema migration.
    """

    def __init__(self):
        super().__init__()
        if getattr(settings, "PRIVATE_STORAGE_BACKEND", "filesystem") == "s3":
            from storages.backends.s3 import S3Storage

            self._backend = S3Storage()
        else:
            self._backend = FileSystemStorage(
                location=settings.PRIVATE_MEDIA_ROOT,
                file_permissions_mode=0o600,
                directory_permissions_mode=0o700,
            )

    def _open(self, name, mode="rb"):
        return self._backend.open(name, mode)

    def save(self, name, content, max_length=None):
        return self._backend.save(name, content, max_length=max_length)

    def delete(self, name):
        return self._backend.delete(name)

    def exists(self, name):
        return self._backend.exists(name)

    def listdir(self, path):
        return self._backend.listdir(path)

    def size(self, name):
        return self._backend.size(name)

    def get_modified_time(self, name):
        return self._backend.get_modified_time(name)

    def get_accessed_time(self, name):
        return self._backend.get_accessed_time(name)

    def get_available_name(self, name, max_length=None):
        return self._backend.get_available_name(name, max_length=max_length)

    def path(self, name):
        return self._backend.path(name)

    def url(self, name):
        raise ValueError("Private files do not have public URLs.")


private_media_storage = PrivateMediaStorage()
