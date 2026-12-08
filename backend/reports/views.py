from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsRecordsPersonnelOrAdmin
from api.serializers import ErrorResponseSerializer

from .serializers import (
    CompletionReportSerializer,
    DateRangeFilterSerializer,
    EmptyReportFilterSerializer,
    QueueReportSerializer,
    TurnaroundReportSerializer,
    VolumeFilterSerializer,
    VolumeReportSerializer,
)
from .services import (
    get_completion_report,
    get_queue_report,
    get_turnaround_report,
    get_volume_report,
)


REPORT_ERRORS = {
    status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
    status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
    status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
}


class ReportAPIView(APIView):
    permission_classes = (IsAuthenticated, IsRecordsPersonnelOrAdmin)
    filter_serializer_class = EmptyReportFilterSerializer

    def get_filters(self):
        serializer = self.filter_serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class QueueReportView(ReportAPIView):
    @extend_schema(
        tags=["Reports"],
        responses={status.HTTP_200_OK: QueueReportSerializer, **REPORT_ERRORS},
        examples=[
            OpenApiExample(
                "Current request queue",
                value={
                    "total_count": 11,
                    "pending_count": 4,
                    "status_counts": {
                        "SUBMITTED": 1,
                        "UNDER_VERIFICATION": 1,
                        "FOR_PROCESSING": 1,
                        "READY_FOR_RELEASE": 1,
                        "RELEASED": 5,
                        "REJECTED": 2,
                    },
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request):
        self.get_filters()
        return Response(QueueReportSerializer(get_queue_report()).data)


class VolumeReportView(ReportAPIView):
    filter_serializer_class = VolumeFilterSerializer

    @extend_schema(
        tags=["Reports"],
        parameters=[VolumeFilterSerializer],
        responses={status.HTTP_200_OK: VolumeReportSerializer, **REPORT_ERRORS},
        examples=[
            OpenApiExample(
                "Monthly request volume",
                value={
                    "from": "2026-11-01",
                    "to": "2026-11-30",
                    "group_by": "month",
                    "total_count": 8,
                    "groups": [
                        {
                            "period_start": "2026-11-01",
                            "document_type": {
                                "id": 1,
                                "code": "COE",
                                "name": "Certificate of Enrollment",
                            },
                            "request_count": 4,
                        }
                    ],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request):
        filters = self.get_filters()
        report = get_volume_report(
            from_date=filters["from"],
            to_date=filters["to"],
            group_by=filters["group_by"],
        )
        return Response(VolumeReportSerializer(report).data)


class TurnaroundReportView(ReportAPIView):
    filter_serializer_class = DateRangeFilterSerializer

    @extend_schema(
        tags=["Reports"],
        parameters=[DateRangeFilterSerializer],
        responses={status.HTTP_200_OK: TurnaroundReportSerializer, **REPORT_ERRORS},
        examples=[
            OpenApiExample(
                "Turnaround by document type",
                value={
                    "from": "2026-11-01",
                    "to": "2026-11-30",
                    "unit": "hours",
                    "released_count": 3,
                    "groups": [
                        {
                            "document_type": {
                                "id": 1,
                                "code": "COE",
                                "name": "Certificate of Enrollment",
                            },
                            "request_count": 3,
                            "average_hours": 40.0,
                        }
                    ],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request):
        filters = self.get_filters()
        report = get_turnaround_report(
            from_date=filters["from"],
            to_date=filters["to"],
        )
        return Response(TurnaroundReportSerializer(report).data)


class CompletionReportView(ReportAPIView):
    filter_serializer_class = DateRangeFilterSerializer

    @extend_schema(
        tags=["Reports"],
        parameters=[DateRangeFilterSerializer],
        responses={status.HTTP_200_OK: CompletionReportSerializer, **REPORT_ERRORS},
        examples=[
            OpenApiExample(
                "Completions by date and document type",
                value={
                    "from": "2026-11-01",
                    "to": "2026-11-30",
                    "completed_count": 3,
                    "groups": [
                        {
                            "completion_date": "2026-11-10",
                            "document_type": {
                                "id": 1,
                                "code": "COE",
                                "name": "Certificate of Enrollment",
                            },
                            "completed_count": 3,
                        }
                    ],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request):
        filters = self.get_filters()
        report = get_completion_report(
            from_date=filters["from"],
            to_date=filters["to"],
        )
        return Response(CompletionReportSerializer(report).data)
