from django_filters.rest_framework import DjangoFilterBackend
from django.http import FileResponse, Http404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdministrator, IsRecordsPersonnelOrAdmin, IsStudent
from api.serializers import ErrorResponseSerializer

from .models import DocumentRequest
from .queries import get_staff_detail, staff_queue
from .serializers import (
    AssignRequestSerializer,
    ConfirmCompleteSerializer,
    DocumentRequestCreateSerializer,
    DocumentRequestDetailSerializer,
    DocumentRequestListSerializer,
    MarkReadySerializer,
    RejectRequestSerializer,
    ReleaseRequestSerializer,
    StaffRequestDetailSerializer,
    StaffRequestFilterSerializer,
    StaffRequestListSerializer,
    StartVerificationSerializer,
    WorkflowResultSerializer,
)
from .services import authorize_workflow_action, get_attachment_for_download


REQUEST_EXAMPLE = {
    "id": 1,
    "request_number": "DR-2026-000001",
    "document_type": {
        "id": 1,
        "code": "COG",
        "name": "Certificate of Grades",
    },
    "copies": 1,
    "purpose": "Scholarship application",
    "status": "SUBMITTED",
    "submitted_at": "2026-11-21T16:00:00+08:00",
}


def _workflow_result_queryset():
    return DocumentRequest.objects.select_related(
        "assigned_to",
        "release_record",
    ).prefetch_related("events__actor")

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
FORBIDDEN_EXAMPLE = OpenApiExample(
    "Forbidden",
    value={
        "error": {
            "code": "forbidden",
            "message": "Student access is required.",
            "details": {},
        }
    },
    response_only=True,
    status_codes=["403"],
)


@extend_schema_view(
    get=extend_schema(
        tags=["Student requests"],
        responses={
            status.HTTP_200_OK: DocumentRequestListSerializer(many=True),
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Student requests",
                value=REQUEST_EXAMPLE,
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                "Invalid filter",
                value={
                    "error": {
                        "code": "validation_error",
                        "message": "The request could not be processed.",
                        "details": {"status": ["Select a valid choice."]},
                    }
                },
                response_only=True,
                status_codes=["400"],
            ),
            UNAUTHENTICATED_EXAMPLE,
            FORBIDDEN_EXAMPLE,
        ],
    ),
    post=extend_schema(
        tags=["Student requests"],
        request=DocumentRequestCreateSerializer,
        responses={
            status.HTTP_201_CREATED: DocumentRequestDetailSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Submit request",
                value={
                    "document_type": 2,
                    "copies": 1,
                    "purpose": "Scholarship application",
                    "files": ["<binary school-id.pdf>"],
                    "file_requirements": [1],
                },
                request_only=True,
            ),
            OpenApiExample(
                "Created request",
                value={
                    **REQUEST_EXAMPLE,
                    "release_instructions": "",
                    "attachments": [
                        {
                            "id": 1,
                            "requirement": 1,
                            "original_name": "school-id.pdf",
                            "content_type": "application/pdf",
                            "size": 104857,
                            "uploaded_at": "2026-11-21T16:00:00+08:00",
                        }
                    ],
                    "release_record": None,
                    "timeline": [
                        {
                            "id": 1,
                            "event_type": "CREATED",
                            "from_status": "",
                            "to_status": "SUBMITTED",
                            "actor": "Records Office",
                            "note": "",
                            "created_at": "2026-11-21T16:00:00+08:00",
                        }
                    ],
                },
                response_only=True,
                status_codes=["201"],
            ),
            OpenApiExample(
                "Validation error",
                value={
                    "error": {
                        "code": "validation_error",
                        "message": "The request could not be processed.",
                        "details": {"copies": ["Copies must be between 1 and 5."]},
                    }
                },
                response_only=True,
                status_codes=["400"],
            ),
            UNAUTHENTICATED_EXAMPLE,
            FORBIDDEN_EXAMPLE,
        ],
    ),
)
class DocumentRequestListCreateView(ListCreateAPIView):
    queryset = DocumentRequest.objects.none()
    permission_classes = (IsStudent,)
    parser_classes = (MultiPartParser,)
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ("status", "document_type")

    def get_queryset(self):
        return (
            DocumentRequest.objects.filter(student=self.request.user)
            .select_related("document_type")
            .order_by("-submitted_at", "-id")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return DocumentRequestCreateSerializer
        return DocumentRequestListSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document_request = serializer.save(student=request.user)
        response_serializer = DocumentRequestDetailSerializer(
            document_request,
            context=self.get_serializer_context(),
        )
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class DocumentRequestDetailView(RetrieveAPIView):
    queryset = DocumentRequest.objects.none()
    permission_classes = (IsStudent,)
    serializer_class = DocumentRequestDetailSerializer

    def get_queryset(self):
        return (
            DocumentRequest.objects.filter(student=self.request.user)
            .select_related("document_type", "release_record")
            .prefetch_related("events", "attachments__requirement")
        )

    @extend_schema(
        tags=["Student requests"],
        responses={
            status.HTTP_200_OK: DocumentRequestDetailSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Request detail",
                value={
                    **REQUEST_EXAMPLE,
                    "release_instructions": "",
                    "attachments": [],
                    "release_record": None,
                    "timeline": [],
                },
                response_only=True,
                status_codes=["200"],
            ),
            UNAUTHENTICATED_EXAMPLE,
            FORBIDDEN_EXAMPLE,
            OpenApiExample(
                "Not found",
                value={
                    "error": {
                        "code": "not_found",
                        "message": "No DocumentRequest matches the given query.",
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

    @extend_schema(exclude=True)
    def patch(self, request, *args, **kwargs):
        self.get_object()
        raise PermissionDenied("Submitted requests cannot be edited.")

    @extend_schema(exclude=True)
    def put(self, request, *args, **kwargs):
        self.get_object()
        raise PermissionDenied("Submitted requests cannot be edited.")

    @extend_schema(exclude=True)
    def delete(self, request, *args, **kwargs):
        self.get_object()
        raise PermissionDenied("Submitted requests cannot be cancelled.")


class RequestAttachmentDownloadView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Request attachments"],
        responses={
            (status.HTTP_200_OK, "application/pdf"): OpenApiResponse(
                response=OpenApiTypes.BINARY,
                description="Private PDF attachment download.",
            ),
            (status.HTTP_200_OK, "image/jpeg"): OpenApiResponse(
                response=OpenApiTypes.BINARY,
                description="Private JPEG attachment download.",
            ),
            (status.HTTP_200_OK, "image/png"): OpenApiResponse(
                response=OpenApiTypes.BINARY,
                description="Private PNG attachment download.",
            ),
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
    )
    def get(self, request, pk, attachment_id):
        attachment = get_attachment_for_download(
            request_id=pk,
            attachment_id=attachment_id,
            actor=request.user,
        )
        try:
            attachment_file = attachment.file.open("rb")
        except FileNotFoundError as exc:
            raise Http404("Attachment file was not found.") from exc
        response = FileResponse(
            attachment_file,
            as_attachment=True,
            filename=attachment.original_name,
            content_type=attachment.content_type,
        )
        response["Cache-Control"] = "private, no-store"
        return response


class StaffRequestListView(ListAPIView):
    queryset = DocumentRequest.objects.none()
    serializer_class = StaffRequestListSerializer
    permission_classes = (IsAuthenticated, IsRecordsPersonnelOrAdmin)
    filter_backends = ()

    def get_queryset(self):
        filter_serializer = StaffRequestFilterSerializer(data=self.request.query_params)
        filter_serializer.is_valid(raise_exception=True)
        return staff_queue(actor=self.request.user, filters=filter_serializer.validated_data)

    @extend_schema(
        tags=["Staff requests"],
        parameters=[StaffRequestFilterSerializer],
        responses={
            status.HTTP_200_OK: StaffRequestListSerializer(many=True),
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Staff request queue",
                value={
                    "count": 1,
                    "next": None,
                    "previous": None,
                    "results": [
                        {
                            "id": 1,
                            "request_number": "DR-2026-000001",
                            "student": {
                                "id": 2,
                                "student_number": "2026-0001",
                                "first_name": "Test",
                                "last_name": "Student",
                            },
                            "document_type": {
                                "id": 1,
                                "code": "COE",
                                "name": "Certificate of Enrollment",
                            },
                            "copies": 1,
                            "status": "SUBMITTED",
                            "assigned_to": None,
                            "submitted_at": "2026-11-21T16:00:00+08:00",
                        }
                    ],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class StaffRequestDetailView(RetrieveAPIView):
    queryset = DocumentRequest.objects.none()
    serializer_class = StaffRequestDetailSerializer
    permission_classes = (IsAuthenticated, IsRecordsPersonnelOrAdmin)

    def get_object(self):
        return get_staff_detail(request_id=self.kwargs["pk"], actor=self.request.user)

    @extend_schema(
        tags=["Staff requests"],
        responses={
            status.HTTP_200_OK: StaffRequestDetailSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Assigned request detail",
                value={
                    "id": 1,
                    "request_number": "DR-2026-000001",
                    "status": "UNDER_VERIFICATION",
                    "attachments": [],
                    "release_record": None,
                    "timeline": [],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AssignRequestView(APIView):
    permission_classes = (IsAuthenticated, IsAdministrator)

    @extend_schema(
        tags=["Staff assignment"],
        request=AssignRequestSerializer,
        responses={
            status.HTTP_200_OK: StaffRequestDetailSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Assign request",
                value={"assignee_id": 12},
                request_only=True,
            ),
            OpenApiExample(
                "Assigned request",
                value={
                    "id": 1,
                    "request_number": "DR-2026-000001",
                    "status": "SUBMITTED",
                    "assigned_to": {
                        "id": 12,
                        "username": "records.user",
                        "first_name": "Records",
                        "last_name": "Officer",
                    },
                    "attachments": [],
                    "release_record": None,
                    "timeline": [],
                },
                response_only=True,
                status_codes=["200"],
            ),
        ],
    )
    def post(self, request, pk):
        serializer = AssignRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document_request = serializer.save(request_id=pk, actor=request.user)
        document_request = get_staff_detail(request_id=document_request.pk, actor=request.user)
        return Response(StaffRequestDetailSerializer(document_request).data)


WORKFLOW_ERROR_RESPONSES = {
    status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
    status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
    status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
    status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
    status.HTTP_409_CONFLICT: ErrorResponseSerializer,
}

INVALID_TRANSITION_EXAMPLE = OpenApiExample(
    "Invalid transition",
    value={
        "error": {
            "code": "invalid_transition",
            "message": "Cannot transition from SUBMITTED to FOR_PROCESSING.",
            "details": {},
        }
    },
    response_only=True,
    status_codes=["409"],
)


class WorkflowActionView(APIView):
    permission_classes = (IsAuthenticated, IsRecordsPersonnelOrAdmin)
    serializer_class = None
    expected_status = None
    target_status = None

    def post(self, request, pk):
        authorize_workflow_action(
            request_id=pk,
            actor=request.user,
            expected_status=self.expected_status,
            target_status=self.target_status,
        )
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        document_request = serializer.save(request_id=pk, actor=request.user)
        document_request = _workflow_result_queryset().get(pk=document_request.pk)
        return Response(WorkflowResultSerializer(document_request).data)


class StartVerificationView(WorkflowActionView):
    serializer_class = StartVerificationSerializer
    expected_status = DocumentRequest.Status.SUBMITTED
    target_status = DocumentRequest.Status.UNDER_VERIFICATION

    @extend_schema(
        tags=["Staff workflow"],
        request=StartVerificationSerializer,
        responses={status.HTTP_200_OK: WorkflowResultSerializer, **WORKFLOW_ERROR_RESPONSES},
        examples=[
            OpenApiExample("Start verification", value={"note": "Review started."}, request_only=True),
            INVALID_TRANSITION_EXAMPLE,
        ],
    )
    def post(self, request, pk):
        return super().post(request, pk)


class ConfirmCompleteView(WorkflowActionView):
    serializer_class = ConfirmCompleteSerializer
    expected_status = DocumentRequest.Status.UNDER_VERIFICATION
    target_status = DocumentRequest.Status.FOR_PROCESSING

    @extend_schema(
        tags=["Staff workflow"],
        request=ConfirmCompleteSerializer,
        responses={status.HTTP_200_OK: WorkflowResultSerializer, **WORKFLOW_ERROR_RESPONSES},
        examples=[
            OpenApiExample(
                "Confirm complete",
                value={"completeness_confirmed": True, "note": "Requirements complete."},
                request_only=True,
            ),
            INVALID_TRANSITION_EXAMPLE,
        ],
    )
    def post(self, request, pk):
        return super().post(request, pk)


class RejectRequestView(WorkflowActionView):
    serializer_class = RejectRequestSerializer
    expected_status = DocumentRequest.Status.UNDER_VERIFICATION
    target_status = DocumentRequest.Status.REJECTED

    @extend_schema(
        tags=["Staff workflow"],
        request=RejectRequestSerializer,
        responses={status.HTTP_200_OK: WorkflowResultSerializer, **WORKFLOW_ERROR_RESPONSES},
        examples=[
            OpenApiExample(
                "Reject request",
                value={},
                request_only=True,
            ),
            INVALID_TRANSITION_EXAMPLE,
        ],
    )
    def post(self, request, pk):
        return super().post(request, pk)


class MarkReadyView(WorkflowActionView):
    serializer_class = MarkReadySerializer
    expected_status = DocumentRequest.Status.FOR_PROCESSING
    target_status = DocumentRequest.Status.READY_FOR_RELEASE

    @extend_schema(
        tags=["Staff workflow"],
        request=MarkReadySerializer,
        responses={status.HTTP_200_OK: WorkflowResultSerializer, **WORKFLOW_ERROR_RESPONSES},
        examples=[
            OpenApiExample(
                "Mark ready",
                value={"release_instructions": "Claim at the Records Office counter."},
                request_only=True,
            ),
            INVALID_TRANSITION_EXAMPLE,
        ],
    )
    def post(self, request, pk):
        return super().post(request, pk)


class ReleaseRequestView(WorkflowActionView):
    serializer_class = ReleaseRequestSerializer
    expected_status = DocumentRequest.Status.READY_FOR_RELEASE
    target_status = DocumentRequest.Status.RELEASED

    @extend_schema(
        tags=["Staff workflow"],
        request=ReleaseRequestSerializer,
        responses={status.HTTP_200_OK: WorkflowResultSerializer, **WORKFLOW_ERROR_RESPONSES},
        examples=[
            OpenApiExample(
                "Record release",
                value={
                    "recipient_name": "Test Student",
                    "delivery_method": "Records Office pickup",
                },
                request_only=True,
            ),
            OpenApiExample(
                "Released request",
                value={
                    "id": 1,
                    "request_number": "DR-2026-000001",
                    "status": "RELEASED",
                    "assigned_to": {
                        "id": 12,
                        "username": "records.user",
                        "first_name": "Records",
                        "last_name": "Officer",
                    },
                    "verification_started_at": "2026-11-21T14:00:00+08:00",
                    "verification_completed_at": "2026-11-21T14:30:00+08:00",
                    "ready_at": "2026-11-21T15:30:00+08:00",
                    "released_at": "2026-11-21T16:00:00+08:00",
                    "release_instructions": "Claim at the Records Office.",
                    "release_record": {
                        "released_at": "2026-11-21T16:00:00+08:00",
                        "recipient_name": "Test Student",
                        "delivery_method": "Records Office pickup",
                        "released_by": {
                            "id": 12,
                            "username": "records.user",
                            "first_name": "Records",
                            "last_name": "Officer",
                        },
                    },
                    "timeline": [],
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                "Invalid release transition",
                value={
                    "error": {
                        "code": "invalid_transition",
                        "message": "Cannot transition from SUBMITTED to RELEASED.",
                        "details": {},
                    }
                },
                response_only=True,
                status_codes=["409"],
            ),
        ],
    )
    def post(self, request, pk):
        return super().post(request, pk)
