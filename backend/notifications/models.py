from django.conf import settings
from django.db import models

from docrequests.models import DocumentRequest


class Notification(models.Model):
    class Kind(models.TextChoices):
        STATUS_CHANGED = "STATUS_CHANGED", "Status changed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    request = models.ForeignKey(
        DocumentRequest,
        on_delete=models.SET_NULL,
        related_name="notifications",
        null=True,
        blank=True,
    )
    kind = models.CharField(max_length=24, choices=Kind.choices)
    title = models.CharField(max_length=150)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=("recipient", "read_at", "-created_at"),
                name="notification_inbox_idx",
            ),
            models.Index(
                fields=("recipient", "-created_at", "-id"),
                name="notification_recency_idx",
            ),
        ]

    def __str__(self):
        return f"{self.recipient}: {self.title}"
