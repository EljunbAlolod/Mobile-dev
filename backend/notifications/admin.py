from django.contrib import admin

from docrequests.admin import ReadOnlyAdminMixin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("recipient", "kind", "request", "created_at", "read_at")
    list_filter = ("kind", "read_at")
    search_fields = ("recipient__username", "request__request_number", "title", "body")
