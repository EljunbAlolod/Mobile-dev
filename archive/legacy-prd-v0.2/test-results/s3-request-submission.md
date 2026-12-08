# S3 Request Submission Verification

Date: November 21, 2026

## Acceptance coverage

- BR-1 and REQ-3: yearly `DR-YYYY-NNNNNN` numbers are allocated from a locked PostgreSQL counter; 20 simultaneous submissions using distinct document types produced 20 unique sequential numbers.
- BR-1 and BR-11: the number year is derived from Asia/Manila local time while timestamps remain timezone-aware; the UTC/Manila New Year boundary is tested.
- BR-2 and REQ-6: copies must be between one and the active document type's maximum.
- BR-3 and REQ-6: purpose is trimmed, required, and limited to 3 through 255 characters.
- REQ-2: successful creation returns the request number, server submission timestamp, and SUBMITTED status.
- REQ-7: creation writes an immutable CREATED event in the same transaction.
- RBAC-1: list and detail querysets are scoped to the authenticated student; another student's request returns 404.
- Submitted requests cannot be edited or cancelled; PUT, PATCH, and DELETE return the standard forbidden response.
- Student lists are newest first, paginated by 20, and filterable by status and document type.
- Catalog rules are reloaded and locked during creation so stale or concurrently changed document types cannot bypass active/copy validation.

## Automated results

- Full PostgreSQL suite: 54 tests passed.
- The 20-thread concurrency test uses 20 distinct document types so contention occurs on the yearly counter itself.
- The complete suite passed twice against the preserved test database during S3 development.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no warnings or schema validation errors.

## Live PostgreSQL API check

A temporary fake student authenticated and submitted a Certificate of Grades request through DRF. The request, counter, and CREATED event were verified in PostgreSQL; list, filter, and detail retrieval succeeded. All temporary records and tokens were removed afterward.
