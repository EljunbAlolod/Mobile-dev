from django.urls import path

from .views import (
    AssignRequestView,
    ConfirmCompleteView,
    DocumentRequestDetailView,
    DocumentRequestListCreateView,
    MarkReadyView,
    RejectRequestView,
    RequestAttachmentDownloadView,
    ReleaseRequestView,
    StaffRequestDetailView,
    StaffRequestListView,
    StartVerificationView,
)


app_name = "docrequests"

urlpatterns = [
    path("requests/", DocumentRequestListCreateView.as_view(), name="request-list"),
    path(
        "requests/<int:pk>/",
        DocumentRequestDetailView.as_view(),
        name="request-detail",
    ),
    path(
        "requests/<int:pk>/attachments/<int:attachment_id>/download/",
        RequestAttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
    path(
        "staff/requests/",
        StaffRequestListView.as_view(),
        name="staff-request-list",
    ),
    path(
        "staff/requests/<int:pk>/",
        StaffRequestDetailView.as_view(),
        name="staff-request-detail",
    ),
    path(
        "staff/requests/<int:pk>/assign/",
        AssignRequestView.as_view(),
        name="assign-request",
    ),
    path(
        "staff/requests/<int:pk>/start-verification/",
        StartVerificationView.as_view(),
        name="start-verification",
    ),
    path(
        "staff/requests/<int:pk>/confirm-complete/",
        ConfirmCompleteView.as_view(),
        name="confirm-complete",
    ),
    path(
        "staff/requests/<int:pk>/reject/",
        RejectRequestView.as_view(),
        name="reject",
    ),
    path(
        "staff/requests/<int:pk>/mark-ready/",
        MarkReadyView.as_view(),
        name="mark-ready",
    ),
    path(
        "staff/requests/<int:pk>/release/",
        ReleaseRequestView.as_view(),
        name="release",
    ),
]
