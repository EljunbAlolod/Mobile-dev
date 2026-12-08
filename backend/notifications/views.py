from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.serializers import ErrorResponseSerializer

from .models import Notification
from .pagination import NotificationPagination
from .serializers import (
    NotificationFilterSerializer,
    NotificationSerializer,
)


NOTIFICATION_EXAMPLE = {
    "id": 42,
    "request": 17,
    "kind": "STATUS_CHANGED",
    "title": "Request Ready for Release",
    "body": (
        "Request DR-2026-000017 is now Ready for Release. "
        "Claim at the Records Office."
    ),
    "created_at": "2026-11-22T10:00:00+08:00",
    "read_at": None,
}


class NotificationListView(ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = NotificationPagination
    filter_backends = ()

    def get_queryset(self):
        filter_serializer = NotificationFilterSerializer(data=self.request.query_params)
        filter_serializer.is_valid(raise_exception=True)
        queryset = Notification.objects.filter(recipient=self.request.user).order_by(
            "-created_at", "-id"
        )
        self.unread_count = queryset.filter(read_at__isnull=True).count()
        if filter_serializer.validated_data.get("unread") == "true":
            queryset = queryset.filter(read_at__isnull=True)
        return queryset

    def get_paginated_response(self, data):
        self.paginator.unread_count = self.unread_count
        return super().get_paginated_response(data)

    @extend_schema(
        tags=["Notifications"],
        parameters=[NotificationFilterSerializer],
        responses={
            status.HTTP_200_OK: NotificationSerializer(many=True),
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Notification inbox",
                value={
                    "count": 1,
                    "next": None,
                    "previous": None,
                    "unread_count": 1,
                    "results": [NOTIFICATION_EXAMPLE],
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationReadView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Notifications"],
        request=None,
        responses={
            status.HTTP_200_OK: NotificationSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Read notification",
                value={
                    **NOTIFICATION_EXAMPLE,
                    "read_at": "2026-11-22T10:05:00+08:00",
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def post(self, request, pk):
        try:
            notification = Notification.objects.get(pk=pk, recipient=request.user)
        except Notification.DoesNotExist as exc:
            raise NotFound("Notification was not found.") from exc

        if notification.read_at is None:
            Notification.objects.filter(
                pk=notification.pk,
                recipient=request.user,
                read_at__isnull=True,
            ).update(read_at=timezone.now())
            notification.refresh_from_db()
        return Response(NotificationSerializer(notification).data)


class NotificationReadAllView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Notifications"],
        request=None,
        responses={
            status.HTTP_204_NO_CONTENT: None,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
            status.HTTP_403_FORBIDDEN: ErrorResponseSerializer,
        },
    )
    def post(self, request):
        Notification.objects.filter(
            recipient=request.user,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)
