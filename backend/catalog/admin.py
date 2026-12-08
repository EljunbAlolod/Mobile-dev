from django.contrib import admin

from .models import DocumentRequirement, DocumentType


class DocumentRequirementInline(admin.TabularInline):
    model = DocumentRequirement
    extra = 0
    ordering = ("sort_order", "id")


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "max_copies", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "description")
    inlines = (DocumentRequirementInline,)


@admin.register(DocumentRequirement)
class DocumentRequirementAdmin(admin.ModelAdmin):
    list_display = (
        "label",
        "document_type",
        "requires_upload",
        "sort_order",
    )
    list_filter = ("requires_upload", "document_type")
    search_fields = ("label", "description", "document_type__code", "document_type__name")
    ordering = ("document_type", "sort_order", "id")
