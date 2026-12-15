"""Operational views that are not part of the public API."""

from django.db import connection
from django.http import Http404, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_safe

from docrequests.storage import private_media_storage


@require_safe
def health_check(request):
    """Report process readiness and basic database connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"})


APK_OBJECT_KEY = "releases/student-documents-0.1.0-vercel.apk"
GUIDE_OBJECT_KEY = "releases/student-documents-adviser-demo-guide.docx"


def _release_download(key, filename, content_type):
    """Stream a release artifact from private object storage as a download."""
    if not private_media_storage.exists(key):
        raise Http404("File not found.")
    file_obj = private_media_storage.open(key, "rb")

    def chunks():
        try:
            while True:
                data = file_obj.read(8192)
                if not data:
                    break
                yield data
        finally:
            file_obj.close()

    response = StreamingHttpResponse(chunks(), content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Content-Length"] = str(private_media_storage.size(key))
    return response


@require_safe
def download_apk(request):
    """Public adviser download linked from the sign-in page."""
    return _release_download(
        APK_OBJECT_KEY,
        "student-documents-0.1.0-vercel.apk",
        "application/vnd.android.package-archive",
    )


@require_safe
def download_guide(request):
    """Public adviser demo-guide download linked from the sign-in page."""
    return _release_download(
        GUIDE_OBJECT_KEY,
        "student-documents-adviser-demo-guide.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
