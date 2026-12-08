# S8 Notifications Verification

Date: November 21, 2026

## Acceptance coverage

- BR-8: notifications remain in-app only; no email, SMS, or push delivery was added.
- NTF-1: request submission and every T2-T6 status change create one unread `STATUS_CHANGED` notification for the student in the same transaction as the request/event change.
- Rejection notifications contain the complete rejection reason, and ready notifications contain release instructions.
- Initial assignment, reassignment, and unassigned self-claim create an `ASSIGNED` notification for the new/current records assignee only.
- Notification failures roll back submission, assignment, status, event, release record, timestamps, counters, attachment rows, and stored files through the existing transactional service paths.
- NTF-2: every authenticated role can list only its own notifications, newest first, paginated at 20 items.
- Inbox responses include post-filter `count`, caller-wide `unread_count`, pagination links, and notification results without exposing recipient identity.
- `unread=true` returns only unread rows. Other `unread` values return HTTP 400.
- Mark-one uses a server-generated aware timestamp, is idempotent, and preserves the first read time under repeated calls.
- Foreign and missing notification IDs return the same HTTP 404 response without modifying either notification.
- Mark-all updates only the caller's existing unread notifications with one server timestamp, preserves already-read and foreign rows, and remains idempotent with HTTP 204.
- Notification records remain read-only in Django admin.

## API coverage

- `GET /api/v1/notifications/`
- `GET /api/v1/notifications/?unread=true`
- `POST /api/v1/notifications/{id}/read/`
- `POST /api/v1/notifications/read-all/`

OpenAPI documents the `unread` and `page` parameters, the custom paginated envelope with `unread_count`, notification rows, mark-one response, mark-all HTTP 204, examples, and standard errors. Final review corrected an initially double-paginated response schema.

## Migration

`notifications.0002_notification_notification_recency_idx` applied successfully to development PostgreSQL. It adds `(recipient, -created_at, -id)` for the normal newest-first inbox while retaining the existing unread-filter index.

## Automated results

- Focused notification and API suite: 12 tests passed after final schema/index review.
- Full PostgreSQL suite: 109 tests passed.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no schema validation errors.
- `git diff --check`: no whitespace errors.

## Live PostgreSQL API check

A temporary student submitted multipart request `DR-2026-000005`; temporary records personnel then claimed it and started verification.

- Student inbox count/unread count: 2/2
- Student titles: `Request Under Verification`, `Request Submitted`
- `unread=true` count: 2
- Records inbox count/unread count: 1/1
- Records notification title: `Request assigned`
- Repeated mark-one preserved the first `read_at`
- Student access to the records notification returned HTTP 404
- Mark-all returned HTTP 204
- Student unread count after mark-all: 0
- Records unread count remained 1

The temporary users, JWT records, request, events, notifications, attachment row, and physical file were removed after verification. The consumed request number remains reserved by the yearly counter.

## Review note

Inbox counts and page rows use normal PostgreSQL `READ COMMITTED` behavior. As with standard page-number pagination, concurrent notification delivery or read updates may change values between queries; strict snapshot isolation is not required by NTF-2.
