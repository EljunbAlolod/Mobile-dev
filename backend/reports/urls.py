from django.urls import path

from .views import (
    CompletionReportView,
    QueueReportView,
    TurnaroundReportView,
    VolumeReportView,
)


app_name = "reports"

urlpatterns = [
    path("reports/queue/", QueueReportView.as_view(), name="queue"),
    path("reports/volume/", VolumeReportView.as_view(), name="volume"),
    path("reports/turnaround/", TurnaroundReportView.as_view(), name="turnaround"),
    path("reports/completions/", CompletionReportView.as_view(), name="completions"),
]
