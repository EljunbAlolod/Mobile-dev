from rest_framework import serializers

class StrictQuerySerializer(serializers.Serializer):
    def to_internal_value(self, data):
        unexpected_fields = set(data) - set(self.fields)
        if unexpected_fields:
            raise serializers.ValidationError(
                {
                    field: ["This query parameter is not supported."]
                    for field in sorted(unexpected_fields)
                }
            )
        return super().to_internal_value(data)


class EmptyReportFilterSerializer(StrictQuerySerializer):
    pass


class DateRangeFilterSerializer(StrictQuerySerializer):
    locals()["from"] = serializers.DateField()
    to = serializers.DateField()

    def validate(self, attrs):
        if attrs["from"] > attrs["to"]:
            raise serializers.ValidationError(
                {"to": "End date must be on or after the start date."}
            )
        return attrs


class VolumeFilterSerializer(DateRangeFilterSerializer):
    group_by = serializers.ChoiceField(choices=("day", "week", "month"))


class ReportDocumentTypeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    name = serializers.CharField()


class StatusCountsSerializer(serializers.Serializer):
    SUBMITTED = serializers.IntegerField(min_value=0)
    UNDER_VERIFICATION = serializers.IntegerField(min_value=0)
    FOR_PROCESSING = serializers.IntegerField(min_value=0)
    READY_FOR_RELEASE = serializers.IntegerField(min_value=0)
    RELEASED = serializers.IntegerField(min_value=0)
    REJECTED = serializers.IntegerField(min_value=0)


class QueueReportSerializer(serializers.Serializer):
    total_count = serializers.IntegerField(min_value=0)
    pending_count = serializers.IntegerField(min_value=0)
    status_counts = StatusCountsSerializer()


class DateRangeReportSerializer(serializers.Serializer):
    locals()["from"] = serializers.DateField()
    to = serializers.DateField()


class VolumeGroupSerializer(serializers.Serializer):
    period_start = serializers.DateField()
    document_type = ReportDocumentTypeSerializer()
    request_count = serializers.IntegerField(min_value=1)


class VolumeReportSerializer(DateRangeReportSerializer):
    group_by = serializers.ChoiceField(choices=("day", "week", "month"))
    total_count = serializers.IntegerField(min_value=0)
    groups = VolumeGroupSerializer(many=True)


class TurnaroundGroupSerializer(serializers.Serializer):
    document_type = ReportDocumentTypeSerializer()
    request_count = serializers.IntegerField(min_value=1)
    average_hours = serializers.FloatField(min_value=0)


class TurnaroundReportSerializer(DateRangeReportSerializer):
    unit = serializers.ChoiceField(choices=("hours",))
    released_count = serializers.IntegerField(min_value=0)
    groups = TurnaroundGroupSerializer(many=True)


class CompletionGroupSerializer(serializers.Serializer):
    completion_date = serializers.DateField()
    document_type = ReportDocumentTypeSerializer()
    completed_count = serializers.IntegerField(min_value=1)


class CompletionReportSerializer(DateRangeReportSerializer):
    completed_count = serializers.IntegerField(min_value=0)
    groups = CompletionGroupSerializer(many=True)
