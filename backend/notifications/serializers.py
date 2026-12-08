from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = (
            "id",
            "request",
            "kind",
            "title",
            "body",
            "created_at",
            "read_at",
        )
        read_only_fields = fields


class NotificationFilterSerializer(serializers.Serializer):
    unread = serializers.ChoiceField(choices=("true",), required=False)
