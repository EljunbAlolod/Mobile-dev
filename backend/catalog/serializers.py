from rest_framework import serializers

from .models import DocumentRequirement, DocumentType


class DocumentRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentRequirement
        fields = ("id", "label", "description", "requires_upload", "sort_order")
        read_only_fields = fields


class DocumentTypeSerializer(serializers.ModelSerializer):
    requirements = DocumentRequirementSerializer(many=True, read_only=True)

    class Meta:
        model = DocumentType
        fields = (
            "id",
            "code",
            "name",
            "description",
            "guidelines",
            "max_copies",
            "default_release_instructions",
            "requirements",
        )
        read_only_fields = fields
