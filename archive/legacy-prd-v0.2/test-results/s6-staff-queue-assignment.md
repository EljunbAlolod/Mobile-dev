# S6 Staff Queue and Assignment Verification

Date: November 21, 2026

## Acceptance coverage

- D8: records personnel and administrators can list every request summary, newest first, with page-number pagination at 20 items.
- The staff queue supports the documented `status`, `assigned=me|unassigned`, `document_type`, `submitted_from`, `submitted_to`, and `search` filters. Filters combine with AND and invalid values return HTTP 400.
- Date filters use inclusive Asia/Manila calendar boundaries. Search is case-insensitive over request number, student number, first name, and last name, including multi-term names.
- RBAC-2: records personnel receive HTTP 403 when opening, acting on, or downloading from an unassigned or differently assigned request. Authorization runs before workflow payload or status feedback.
- Administrators can open every staff request detail. Students receive 403 and anonymous callers receive 401 on the staff API.
- TRK-2 and BR-9: staff detail includes student identity, assignee, workflow timestamps, safe attachment metadata, release data, and timelines with staff names. Student timelines continue to expose only `Records Office`.
- ASG-1 and RBAC-4: only an active administrator can assign or reassign a non-closed request to an active records-personnel account.
- Initial assignment writes an `ASSIGNED` event; changing the assignee writes `REASSIGNED`. Both preserve request status, record the administrator, and notify only the new assignee in the same transaction.
- WF-6: RELEASED and REJECTED requests return HTTP 400 for assignment and remain unchanged.
- Invalid, inactive, wrong-role, missing, null, or unchanged assignees return HTTP 400 without assignment, event, or notification writes.
- Forced event and notification failures roll back the entire assignment operation.
- A real two-administrator PostgreSQL race serializes into exactly one `ASSIGNED` event followed by one `REASSIGNED` event, with both assignees notified and a consistent final assignee.

## API coverage

- `GET /api/v1/staff/requests/`
- `GET /api/v1/staff/requests/{id}/`
- `POST /api/v1/staff/requests/{id}/assign/`

OpenAPI includes all queue parameters, pagination behavior, request/response examples, standard errors, and assignment/detail schemas. No S6 model change or migration was required.

## Automated results

- Focused S6, workflow authorization, concurrency, and API suite: 29 tests passed.
- Full PostgreSQL suite: 94 tests passed.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no schema validation errors.
- `git diff --check`: no whitespace errors.

## Live PostgreSQL API check

A temporary student submitted multipart request `DR-2026-000003` with a private attachment. Two records-personnel accounts and one administrator then exercised the S6 API with real JWT-authenticated HTTP requests.

1. Both records users received 403 while the request was unassigned.
2. The administrator assigned the request to the first records user.
3. `assigned=me` plus student-number search returned exactly that request for the first assignee.
4. The first assignee received 200 detail while the second records user received 403.
5. The administrator reassigned the request to the second records user.
6. The old assignee immediately received 403 and the new assignee received 200.
7. PostgreSQL contained `ASSIGNED` then `REASSIGNED` events and one assignment notification for each records user.
8. The student timeline contained `Records Office` as its only actor label.

The temporary users, JWT records, request, events, notifications, attachment row, and physical file were removed after verification. The consumed request number remains reserved by the yearly counter.
