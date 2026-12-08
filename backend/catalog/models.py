from django.core.validators import MinValueValidator
from django.db import models


class DocumentType(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    guidelines = models.TextField(blank=True)
    max_copies = models.PositiveSmallIntegerField(
        default=5,
        validators=(MinValueValidator(1),),
    )
    default_release_instructions = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_copies__gte=1),
                name="catalog_document_type_max_copies_gte_1",
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class DocumentRequirement(models.Model):
    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.CASCADE,
        related_name="requirements",
    )
    label = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    requires_upload = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "id")

    def __str__(self):
        return f"{self.document_type.code} - {self.label}"
