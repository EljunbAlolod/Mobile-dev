# Backend, API, and web verification

**Date:** December 8, 2026
**Database:** PostgreSQL test database retained with `--keepdb`

- `python backend/manage.py check`: passed.
- `python backend/manage.py makemigrations --check --dry-run`: no changes detected.
- Accounts, API, catalog, document requests, notifications, reports, and web console: **130 tests passed**.
- Migrations `accounts.0005_simplify_accounts`, `docrequests.0005_simplify_request_domain`, `docrequests.0006_alter_requestevent_event_type`, and `notifications.0003_remove_assignment_notification_kind` applied successfully.
- Coverage includes authentication and session expiry, roles and object permissions, catalog, multipart attachment validation, workflow, assignment, history, notifications, release recording, queue/volume/completion/turnaround reports, CSRF, and browser workflows.
- Production settings passed `manage.py check`, collected static files, and served Swagger and the browser login with HTTP 200 through Waitress on a local smoke-test port.
- A production-settings Waitress process bound to a restricted USB-tether address returned HTTP 200 from the physical phone. Deployed CSRF-protected console sessions assigned and processed physical request `DR-2026-000012` through release; PostgreSQL retained one attachment, six events, five student notifications, the release record, and the corresponding volume, completion, and turnaround report entries.
- The same deployed path processed signed-release-APK request `DR-2026-000013` through assignment, verification, completeness confirmation, ready-for-release, and release. PostgreSQL and report services confirmed one attachment, six events, five notifications, the release record, and inclusion in all required reports.
