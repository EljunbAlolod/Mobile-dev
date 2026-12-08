from django.contrib import admin

from .models import DocumentRequest, ReleaseRecord, RequestCounter, RequestEvent


class ReadOnlyAdminMixin:
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(DocumentRequest)
class DocumentRequestAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "request_number",
        "student",
        "document_type",
        "status",
        "submitted_at",
    )
    list_filter = ("status", "document_type")
    search_fields = (
        "request_number",
        "student__username",
        "student__first_name",
        "student__last_name",
    )
    date_hierarchy = "submitted_at"


@admin.register(RequestEvent)
class RequestEventAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("request", "event_type", "from_status", "to_status", "created_at")
    list_filter = ("event_type", "to_status")
    search_fields = ("request__request_number", "actor__username", "note")


@admin.register(RequestCounter)
class RequestCounterAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("year", "last_number")


@admin.register(ReleaseRecord)
class ReleaseRecordAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "request",
        "recipient_name",
        "delivery_method",
        "released_by",
        "released_at",
    )
    list_filter = ("delivery_method",)
    search_fields = ("request__request_number", "recipient_name")
