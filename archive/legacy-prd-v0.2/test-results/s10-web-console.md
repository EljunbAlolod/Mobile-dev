# S10 Web Console Verification

Date: November 25, 2026

## Acceptance coverage

- **WEB-1:** Active Records personnel and administrators can use the console. The queue lists summaries for all requests, but only the assignee or an administrator can open details or download attachments. Records personnel can start verification on an unassigned submission from the queue, which claims it through the existing workflow service.
- **WEB-1:** The request detail shows permitted actions for its current status and role. The server rejects unauthorized actions and stale transitions; closed requests cannot be reopened or assigned. Assignment validates that the target is active Records personnel and uses the existing assignment service.
- **WEB-2:** The console uses Django sessions, CSRF-protected login and forms, and POST-only logout. A staff member with a temporary password must change it before accessing the console pages.
- **WEB-3:** The queue is paginated at 20 rows and pagination preserves status, assignment, document type, Manila submission dates, and search filters.
- The dashboard shows all six status counts, the pending total, the caller's assigned count, the five oldest pending requests, and overall average turnaround. The reports page reuses S9 volume, turnaround, and rejection queries with Manila date filters.
- The existing Django admin remains the location for account and catalog management. Request detail shows a read-only timeline and release record.

## Automated results

- Focused console suite: 10 tests passed, including session access, temporary password replacement, HTTPS CSRF validation, attachment visibility, pagination, reassignment, workflow completion and rejection, and hand-computed dashboard and report values.
- Full PostgreSQL suite: 127 tests passed.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: passed. The existing OpenAPI schema applies to the JSON API; console routes serve HTML and session redirects.
- `git diff --check`: passed with Windows line-ending notices only.

## Live HTTP check

On `http://127.0.0.1:8000/console/`, a temporary Records user signed in, found a fake unassigned request using search, and received HTTP 403 for direct detail access and a POST without a CSRF token. After claiming the request through the queue, the user confirmed completeness, marked it ready, and recorded release. The release record, workflow events, student notifications, and report output were verified against development PostgreSQL. Session logout returned to the sign-in page. The fake accounts, document type, request, release record, events, and notifications were removed after the check.
