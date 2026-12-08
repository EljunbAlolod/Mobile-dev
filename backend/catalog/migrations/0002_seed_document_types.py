from django.db import migrations


DOCUMENT_TYPES = (
    {
        "code": "COE",
        "name": "Certificate of Enrollment",
        "description": "Official confirmation of a student's current enrollment.",
        "requirement_label": "Valid school ID",
    },
    {
        "code": "COG",
        "name": "Certificate of Grades",
        "description": "Official certification of grades recorded for a student.",
        "requirement_label": "Valid school ID",
    },
    {
        "code": "TOR",
        "name": "Transcript of Records",
        "description": "Official transcript of the student's academic record.",
        "requirement_label": "Valid school ID and clearance evidence",
    },
)

PLACEHOLDER_GUIDELINES = (
    "Requirements and processing guidance are placeholders pending Records Office confirmation."
)
PLACEHOLDER_RELEASE_INSTRUCTIONS = (
    "Claim hours, location, and release instructions will be confirmed by the Records Office."
)
PLACEHOLDER_REQUIREMENT_DESCRIPTION = (
    "Placeholder upload requirement pending Records Office confirmation."
)


def seed_document_types(apps, schema_editor):
    DocumentType = apps.get_model("catalog", "DocumentType")
    DocumentRequirement = apps.get_model("catalog", "DocumentRequirement")

    for item in DOCUMENT_TYPES:
        document_type, _ = DocumentType.objects.update_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "description": item["description"],
                "guidelines": PLACEHOLDER_GUIDELINES,
                "max_copies": 5,
                "default_release_instructions": PLACEHOLDER_RELEASE_INSTRUCTIONS,
                "is_active": True,
            },
        )
        DocumentRequirement.objects.update_or_create(
            document_type=document_type,
            label=item["requirement_label"],
            defaults={
                "description": PLACEHOLDER_REQUIREMENT_DESCRIPTION,
                "requires_upload": True,
                "sort_order": 1,
            },
        )


def remove_seed_document_types(apps, schema_editor):
    DocumentType = apps.get_model("catalog", "DocumentType")
    DocumentType.objects.filter(code__in=[item["code"] for item in DOCUMENT_TYPES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_document_types, remove_seed_document_types),
    ]
