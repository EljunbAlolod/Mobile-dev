from django.urls import include, path


app_name = "api"
urlpatterns = [
    path("", include("accounts.urls")),
    path("", include("catalog.urls")),
    path("", include("docrequests.urls")),
    path("", include("notifications.urls")),
    path("", include("reports.urls")),
]
