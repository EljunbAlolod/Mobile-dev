from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from api.serializers import ErrorResponseSerializer

from .serializers import (
    ActiveUserTokenRefreshSerializer,
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    TokenRefreshResponseSerializer,
)


VALIDATION_ERROR_EXAMPLE = OpenApiExample(
    "Validation error",
    value={
        "error": {
            "code": "validation_error",
            "message": "The request could not be processed.",
            "details": {"field": ["This field is required."]},
        }
    },
    response_only=True,
    status_codes=["400"],
)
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


@extend_schema_view(
    post=extend_schema(
        request=LoginSerializer,
        responses={
            status.HTTP_200_OK: LoginResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Student login",
                value={"username": "2026-0001", "password": "account-password"},
                request_only=True,
            ),
            OpenApiExample(
                "Successful login",
                value={
                    "access": "access-token",
                    "refresh": "refresh-token",
                    "role": "STUDENT",
                },
                response_only=True,
                status_codes=["200"],
            ),
            VALIDATION_ERROR_EXAMPLE,
            UNAUTHENTICATED_EXAMPLE,
        ],
        auth=[],
    )
)
class LoginView(TokenObtainPairView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = LoginSerializer


@extend_schema_view(
    post=extend_schema(
        request=TokenRefreshSerializer,
        responses={
            status.HTTP_200_OK: TokenRefreshResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Refresh token",
                value={"refresh": "refresh-token"},
                request_only=True,
            ),
            OpenApiExample(
                "Rotated tokens",
                value={"access": "new-access-token", "refresh": "new-refresh-token"},
                response_only=True,
                status_codes=["200"],
            ),
            VALIDATION_ERROR_EXAMPLE,
            UNAUTHENTICATED_EXAMPLE,
        ],
        auth=[],
    )
)
class RefreshView(TokenRefreshView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ActiveUserTokenRefreshSerializer


class LogoutView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        request=LogoutSerializer,
        responses={
            status.HTTP_204_NO_CONTENT: None,
            status.HTTP_400_BAD_REQUEST: ErrorResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Logout",
                value={"refresh": "refresh-token"},
                request_only=True,
            ),
            VALIDATION_ERROR_EXAMPLE,
            UNAUTHENTICATED_EXAMPLE,
        ],
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        responses={
            status.HTTP_200_OK: MeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Student profile",
                value={
                    "id": 1,
                    "username": "2026-0001",
                    "first_name": "Test",
                    "last_name": "Student",
                    "email": "student@example.test",
                    "role": "STUDENT",
                    "student_profile": {
                        "student_number": "2026-0001",
                        "program": "BS Information Technology",
                        "year_level": "4",
                        "contact_number": "09170000000",
                    },
                },
                response_only=True,
                status_codes=["200"],
            ),
            UNAUTHENTICATED_EXAMPLE,
        ],
    )
    def get(self, request):
        return Response(MeSerializer(request.user).data)
