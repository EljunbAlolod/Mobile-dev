from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from docrequests.exceptions import InvalidTransitionError


ERROR_CODES = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "unauthenticated",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_409_CONFLICT: "invalid_transition",
    status.HTTP_429_TOO_MANY_REQUESTS: "throttled",
}


def api_exception_handler(exc, context):
    if isinstance(exc, InvalidTransitionError):
        return Response(
            {
                "error": {
                    "code": "invalid_transition",
                    "message": str(exc),
                    "details": {},
                }
            },
            status=status.HTTP_409_CONFLICT,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    original_data = response.data
    if isinstance(original_data, dict) and "detail" in original_data:
        message = str(original_data["detail"])
        details = {}
    else:
        message = "The request could not be processed."
        details = original_data
    response.data = {
        "error": {
            "code": ERROR_CODES.get(response.status_code, "api_error"),
            "message": message,
            "details": details,
        }
    }
    return response
