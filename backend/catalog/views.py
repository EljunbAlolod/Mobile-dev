from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated

from api.serializers import ErrorResponseSerializer

from .models import DocumentType
from .serializers import DocumentTypeSerializer


DOCUMENT_TYPE_EXAMPLE = {
    "id": 1,
    "code": "COE",
    "name": "Certificate of Enrollment",
    "description": "Official confirmation of current enrollment.",
    "guidelines": "Requirements are placeholders pending Records Office confirmation.",
    "max_copies": 5,
    "default_release_instructions": "Claim instructions will be confirmed by the Records Office.",
    "requirements": [
        {
            "id": 1,
            "label": "Valid school ID",
            "description": "Placeholder requirement pending confirmation.",
            "requires_upload": True,
            "sort_order": 1,
        }
    ],
}

UNAUTHENTICATED_EXAMPLE = OpenApiExample(
    "Unauthenticated",
    value={
        "error": {
            "code": "unauthenticated",
            "message": "Authentication credentials were not provided.",
            "details": {},
        }
    },
    response_only=True,
    status_codes=["401"],
)


class ActiveDocumentTypeQuerysetMixin:
    queryset = DocumentType.objects.filter(is_active=True).prefetch_related("requirements")
    serializer_class = DocumentTypeSerializer
    permission_classes = (IsAuthenticated,)
    filter_backends = ()


class DocumentTypeListView(ActiveDocumentTypeQuerysetMixin, ListAPIView):
    @extend_schema(
        tags=["Catalog"],
        responses={
            status.HTTP_200_OK: DocumentTypeSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Active document types",
                value=DOCUMENT_TYPE_EXAMPLE,
                response_only=True,
                status_codes=["200"],
            ),
            UNAUTHENTICATED_EXAMPLE,
            OpenApiExample(
                "Invalid page",
                value={
                    "error": {
                        "code": "not_found",
                        "message": "Invalid page.",
                        "details": {},
                    }
                },
                response_only=True,
                status_codes=["404"],
            ),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class DocumentTypeDetailView(ActiveDocumentTypeQuerysetMixin, RetrieveAPIView):
    @extend_schema(
        tags=["Catalog"],
        responses={
            status.HTTP_200_OK: DocumentTypeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Document type",
                value=DOCUMENT_TYPE_EXAMPLE,
                response_only=True,
                status_codes=["200"],
            ),
            UNAUTHENTICATED_EXAMPLE,
            OpenApiExample(
                "Not found",
                value={
                    "error": {
                        "code": "not_found",
                        "message": "No DocumentType matches the given query.",
                        "details": {},
                    }
                },
                response_only=True,
                status_codes=["404"],
            ),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
