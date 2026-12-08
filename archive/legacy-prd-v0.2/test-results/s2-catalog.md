# S2 Document Catalog Verification

Date: November 21, 2026

## Acceptance coverage

- CAT-1: authenticated students, records personnel, and administrators can list and retrieve active document types with requirements and guidelines.
- CAT-1: inactive document types are omitted from lists and return the standard 404 response from detail endpoints.
- CAT-2: administrators manage document types and requirements through Django admin.
- CAT-2: repeatable migrations seed Certificate of Enrollment, Certificate of Grades, and Transcript of Records.
- D11: seeded requirements, guidance, and release instructions are explicitly marked as placeholders pending Records Office confirmation.
- Data integrity: `max_copies` is constrained to at least one by serializer/model validation and PostgreSQL.

## Automated results

- Root README test command: 34 tests passed against PostgreSQL.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no schema validation errors.
- Review regression tests cover duplicate-safe pagination, role-based Django admin access, invalid-page errors, nested requirement ordering, and OpenAPI example structure.

## Live PostgreSQL API check

A temporary fake student account authenticated against the running server and retrieved all three active seeded types with their requirements. The temporary account and token records were removed after verification.
