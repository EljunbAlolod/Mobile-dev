"""Settings for a deployed HTTP or HTTPS server."""

from .settings import *  # noqa: F403


DEBUG = False

if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith(  # noqa: F405
    ("unsafe-local-", "replace-with-", "django-insecure-")
):
    raise RuntimeError("Set a unique, strong DJANGO_SECRET_KEY for deployment.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")  # noqa: F405
if not ALLOWED_HOSTS or any(host.startswith(("*", ".")) for host in ALLOWED_HOSTS):
    raise RuntimeError("Set DJANGO_ALLOWED_HOSTS to the exact deployment hostnames.")

private_root = Path(os.getenv("PRIVATE_MEDIA_ROOT", "")).expanduser()  # noqa: F405
if not private_root.is_absolute():
    raise RuntimeError("Set PRIVATE_MEDIA_ROOT to an absolute path on a private volume.")
PRIVATE_MEDIA_ROOT = private_root.resolve()
for public_root in (STATIC_ROOT.resolve(), MEDIA_ROOT.resolve()):  # noqa: F405
    if PRIVATE_MEDIA_ROOT.is_relative_to(public_root) or public_root.is_relative_to(PRIVATE_MEDIA_ROOT):
        raise RuntimeError("Private uploads must not overlap static or public media directories.")

if sslmode := os.getenv("DB_SSLMODE"):  # noqa: F405
    DATABASES["default"]["OPTIONS"]["sslmode"] = sslmode  # noqa: F405

MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")  # noqa: F405
if env_bool("DJANGO_USE_HTTPS"):  # noqa: F405
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    # W005/W021 do not apply to a shared *.onrender.com hostname: forcing
    # HTTPS for all subdomains and browser preload are operator commitments
    # for a dedicated domain, not a hosted subdomain service.
    SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
    if env_bool("DJANGO_TRUST_HTTPS_PROXY"):  # noqa: F405
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
