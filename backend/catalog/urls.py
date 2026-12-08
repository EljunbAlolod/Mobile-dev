from django.urls import path

from .views import DocumentTypeDetailView, DocumentTypeListView


app_name = "catalog"

urlpatterns = [
    path("document-types/", DocumentTypeListView.as_view(), name="document-type-list"),
    path(
        "document-types/<int:pk>/",
        DocumentTypeDetailView.as_view(),
        name="document-type-detail",
    ),
]
