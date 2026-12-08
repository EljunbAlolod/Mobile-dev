# S1 Accounts and Authentication Verification

Date: November 21, 2026

## Acceptance coverage

- AUTH-1: login returns access and refresh tokens, role, and `must_change_password`; invalid credentials return the standard 401 error.
- AUTH-2: access tokens last 30 minutes, refresh tokens last 7 days, rotation issues a new refresh token, and used or logged-out refresh tokens are blacklisted.
- AUTH-3: missing and invalid access tokens return the standard 401 error on all S1 protected endpoints.
- RBAC-3: student users are denied by the shared staff permission class with the standard 403 error.
- Profile: authenticated users can read `/me/`; only students can PATCH their contact number, and other fields are rejected.
- Password change: the current password is verified, Django password validators run, and a successful change clears `must_change_password`.

## Automated results

- Root README test command: 22 tests passed against PostgreSQL.
- `python backend/manage.py check`: no issues.
- `python backend/manage.py makemigrations --check --dry-run`: no changes detected.
- `python backend/manage.py migrate --check`: no pending migrations.
- `python backend/manage.py spectacular --validate`: no schema validation errors.

## Live PostgreSQL API check

A temporary fake student account was created and removed after verification. Login, profile retrieval, contact update, and logout succeeded against the running Django server and PostgreSQL database. No real student information was used.
