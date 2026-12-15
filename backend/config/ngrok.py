"""API-only settings for the loopback upstream of an HTTPS ngrok endpoint."""

from .production import *  # noqa: F403


ROOT_URLCONF = "config.ngrok_urls"
MIDDLEWARE = [  # noqa: F405
    middleware for middleware in MIDDLEWARE
    if middleware != "whitenoise.middleware.WhiteNoiseMiddleware"
]
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# The agent connects by HTTP to a loopback-only Waitress listener configured
# with --url-scheme=https. Do not infer HTTPS from client forwarding headers.
SECURE_PROXY_SSL_HEADER = None
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
