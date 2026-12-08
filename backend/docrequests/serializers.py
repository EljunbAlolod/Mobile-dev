from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import User
from catalog.models import DocumentType

from .models import DocumentRequest, ReleaseRecord, RequestAttachment, RequestEvent
from .services import (
    assign_document_request,
    confirm_complete,
    create_document_request,
    mark_ready,
    reject_request,
    release_request,
    start_verification,
)


class RequestDocumentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentType
        fields = ("id", "code", "name")
        read_only_fields = fields


class RequestEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = RequestEvent
        fields = (
            "id",
            "event_type",
            "from_status",
            "to_status",
            "actor",
            "note",
            "created_at",
        )
        read_only_fields = fields

    def get_actor(self, event) -> str:
        return "Records Office"


class RequestAttachmentSerializer(serializers.ModelSerializer):
    requirement = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = RequestAttachment
        fields = (
            "id",
            "requirement",
            "original_name",
            "content_type",
            "size",
            "uploaded_at",
        )
        read_only_fields = fields


class StudentReleaseRecordSerializer(serializers.ModelSerializer):
    released_by = serializers.SerializerMethodField()

    class Meta:
        model = ReleaseRecord
        fields = (
            "released_at",
            "recipient_name",
            "delivery_method",
            "released_by",
        )
        read_only_fields = fields

    def get_released_by(self, release_record) -> str:
        return "Records Office"


class DocumentRequestListSerializer(serializers.ModelSerializer):
    document_type = RequestDocumentTypeSerializer(read_only=True)

    class Meta:
        model = DocumentRequest
        fields = (
            "id",
            "request_number",
            "document_type",
            "copies",
            "purpose",
            "status",
            "submitted_at",
        )
        read_only_fields = fields


class DocumentRequestDetailSerializer(DocumentRequestListSerializer):
    timeline = RequestEventSerializer(source="events", many=True, read_only=True)
    attachments = RequestAttachmentSerializer(many=True, read_only=True)
    release_record = StudentReleaseRecordSerializer(read_only=True, allow_null=True)

    class Meta(DocumentRequestListSerializer.Meta):
        fields = DocumentRequestListSerializer.Meta.fields + (
            "release_instructions",
            "attachments",
            "release_record",
            "timeline",
        )
        read_only_fields = fields


class DocumentRequestCreateSerializer(serializers.Serializer):
    document_type = serializers.PrimaryKeyRelatedField(
        queryset=DocumentType.objects.all(),
    )
    copies = serializers.IntegerField()
    purpose = serializers.CharField(trim_whitespace=True)
    files = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        default=list,
        write_only=True,
    )
    file_requirements = serializers.ListField(
        child=serializers.CharField(allow_blank=True, trim_whitespace=True),
        required=False,
        default=list,
        write_only=True,
    )

    def to_internal_value(self, data):
        unexpected_fields = set(data) - set(self.fields)
        if unexpected_fields:
            raise serializers.ValidationError(
                {
                    field: ["This field cannot be submitted here."]
                    for field in sorted(unexpected_fields)
                }
            )
        return super().to_internal_value(data)

    def validate(self, attrs):
        if len(attrs["files"]) != len(attrs["file_requirements"]):
            raise serializers.ValidationError(
                {
                    "file_requirements": (
                        "Provide one requirement value for each file."
                    )
                }
            )
        return attrs

    def create(self, validated_data):
        student = validated_data.pop("student")
        files = validated_data.pop("files")
        file_requirement_ids = validated_data.pop("file_requirements")
        try:
            return create_document_request(
                student=student,
                files=files,
                file_requirement_ids=file_requirement_ids,
                **validated_data,
            )
        except DjangoValidationError as exc:
            details = getattr(exc, "message_dict", {"non_field_errors": exc.messages})
            raise serializers.ValidationError(details) from exc


class AssigneeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "first_name", "last_name")
        read_only_fields = fields


class StaffRequestEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = RequestEvent
        fields = (
            "id",
            "event_type",
            "from_status",
            "to_status",
            "actor",
            "note",
            "created_at",
        )
        read_only_fields = fields

    def get_actor(self, event) -> str:
        if event.actor is None:
            return "System"
        return event.actor.get_full_name() or event.actor.username


class ReleaseRecordSerializer(serializers.ModelSerializer):
    released_by = AssigneeSerializer(read_only=True)

    class Meta:
        model = ReleaseRecord
        fields = (
            "released_at",
            "recipient_name",
            "delivery_method",
            "released_by",
        )
        read_only_fields = fields


class StaffStudentSerializer(serializers.ModelSerializer):
    student_number = serializers.CharField(source="username", read_only=True)

    class Meta:
        model = User
        fields = ("id", "student_number", "first_name", "last_name")
        read_only_fields = fields


class StaffRequestListSerializer(serializers.ModelSerializer):
    student = StaffStudentSerializer(read_only=True)
    document_type = RequestDocumentTypeSerializer(read_only=True)
    assigned_to = AssigneeSerializer(read_only=True, allow_null=True)

    class Meta:
        model = DocumentRequest
        fields = (
            "id",
            "request_number",
            "student",
            "document_type",
            "copies",
            "status",
            "assigned_to",
            "submitted_at",
        )
        read_only_fields = fields


class StaffRequestDetailSerializer(StaffRequestListSerializer):
    attachments = RequestAttachmentSerializer(many=True, read_only=True)
    timeline = StaffRequestEventSerializer(source="events", many=True, read_only=True)
    release_record = ReleaseRecordSerializer(read_only=True, allow_null=True)

    class Meta(StaffRequestListSerializer.Meta):
        fields = StaffRequestListSerializer.Meta.fields + (
            "purpose",
            "verification_started_at",
            "verification_completed_at",
            "ready_at",
            "released_at",
            "release_instructions",
            "attachments",
            "release_record",
            "timeline",
        )
        read_only_fields = fields


class StaffRequestFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=DocumentRequest.Status.choices,
        required=False,
    )
    assigned = serializers.ChoiceField(
        choices=("me", "unassigned"),
        required=False,
    )
    document_type = serializers.IntegerField(min_value=1, required=False)
    submitted_from = serializers.DateField(required=False)
    submitted_to = serializers.DateField(required=False)
    search = serializers.CharField(
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        max_length=150,
    )

    def validate(self, attrs):
        submitted_from = attrs.get("submitted_from")
        submitted_to = attrs.get("submitted_to")
        if submitted_from and submitted_to and submitted_from > submitted_to:
            raise serializers.ValidationError(
                {"submitted_to": "End date must be on or after the start date."}
            )
        return attrs


class WorkflowResultSerializer(serializers.ModelSerializer):
    assigned_to = AssigneeSerializer(read_only=True, allow_null=True)
    timeline = StaffRequestEventSerializer(source="events", many=True, read_only=True)
    release_record = ReleaseRecordSerializer(read_only=True, allow_null=True)

    class Meta:
        model = DocumentRequest
        fields = (
            "id",
            "request_number",
            "status",
            "assigned_to",
            "verification_started_at",
            "verification_completed_at",
            "ready_at",
            "released_at",
            "release_instructions",
            "release_record",
            "timeline",
        )
        read_only_fields = fields


class WorkflowActionSerializer(serializers.Serializer):
    service_function = None

    def save(self, **kwargs):
        try:
            return self.service_function(**kwargs, **self.validated_data)
        except DjangoValidationError as exc:
            details = getattr(exc, "message_dict", {"non_field_errors": exc.messages})
            raise serializers.ValidationError(details) from exc


class AssignRequestSerializer(WorkflowActionSerializer):
    service_function = staticmethod(assign_document_request)
    assignee_id = serializers.PrimaryKeyRelatedField(
        source="assignee",
        queryset=User.objects.all(),
    )


class StartVerificationSerializer(WorkflowActionSerializer):
    service_function = staticmethod(start_verification)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class ConfirmCompleteSerializer(WorkflowActionSerializer):
    service_function = staticmethod(confirm_complete)
    completeness_confirmed = serializers.BooleanField()
    note = serializers.CharField(required=False, allow_blank=True, default="")


class RejectRequestSerializer(WorkflowActionSerializer):
    service_function = staticmethod(reject_request)


class MarkReadySerializer(WorkflowActionSerializer):
    service_function = staticmethod(mark_ready)
    release_instructions = serializers.CharField(trim_whitespace=True)


class ReleaseRequestSerializer(WorkflowActionSerializer):
    service_function = staticmethod(release_request)
    recipient_name = serializers.CharField(trim_whitespace=True, max_length=150)
    delivery_method = serializers.CharField(trim_whitespace=True, max_length=150)

    def to_internal_value(self, data):
        unexpected_fields = set(data) - set(self.fields)
        if unexpected_fields:
            raise serializers.ValidationError(
                {
                    field: ["This field cannot be submitted here."]
                    for field in sorted(unexpected_fields)
                }
            )
        return super().to_internal_value(data)
