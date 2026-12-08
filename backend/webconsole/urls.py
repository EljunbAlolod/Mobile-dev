from django.urls import path

from . import views


app_name = "webconsole"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.ConsoleLoginView.as_view(), name="login"),
    path("logout/", views.ConsoleLogoutView.as_view(), name="logout"),
    path("requests/", views.queue, name="queue"),
    path("requests/<int:pk>/", views.detail, name="detail"),
    path("requests/<int:pk>/attachments/<int:attachment_id>/download/", views.attachment, name="attachment"),
    path("requests/<int:pk>/assign/", views.assignment, name="assignment"),
    path("requests/<int:pk>/actions/<slug:action_slug>/", views.workflow_action, name="action"),
    path("reports/", views.reports, name="reports"),
]
