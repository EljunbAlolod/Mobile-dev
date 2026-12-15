from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from .views import download_apk, download_guide, health_check


urlpatterns = [
    path("health/", health_check, name="health"),
    path("download/apk/", download_apk, name="download-apk"),
    path("download/guide/", download_guide, name="download-guide"),
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="api-schema"),
        name="api-docs",
    ),
    path("api/v1/", include("api.urls")),
    path("console/", include("webconsole.urls")),
]
