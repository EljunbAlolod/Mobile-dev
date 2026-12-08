# API reference

The generated [OpenAPI schema](openapi.yaml) contains complete schemas and examples. A running backend exposes `/api/schema/` and Swagger UI at `/api/docs/`. Paths below are relative to `/api/v1/`.

## Authentication and errors

Login accepts `username` and `password` and returns access and refresh tokens plus the account role. Protected requests send `Authorization: Bearer <access>`. Refresh replaces an expired access token; logout revokes the refresh token. Flutter stores tokens in secure storage and returns to login when refresh fails.

Errors use `{ "error": { "code", "message", "details" } }`. Expected statuses include `400` validation, `401` unauthenticated, `403` forbidden, `404` missing or hidden, and `409` invalid workflow transition.

## Endpoints

| Area | Methods and paths |
|---|---|
| Authentication | `POST auth/login/`, `auth/refresh/`, `auth/logout/` |
| Profile | `GET me/` |
| Catalog | `GET document-types/`, `document-types/{id}/` |
| Student requests | `POST requests/`, `GET requests/`, `GET requests/{id}/` |
| Attachments | `GET requests/{id}/attachments/{attachment_id}/download/` |
| Staff queue | `GET staff/requests/`, `GET staff/requests/{id}/` |
| Assignment | `POST staff/requests/{id}/assign/` |
| Workflow | `POST staff/requests/{id}/start-verification/`, `confirm-complete/`, `reject/`, `mark-ready/`, `release/` |
| Notifications | `GET notifications/`, `POST notifications/{id}/read/`, `notifications/read-all/` |
| Reports | `GET reports/queue/`, `reports/volume/`, `reports/completions/`, `reports/turnaround/` |

Submission uses multipart fields `document_type`, `copies`, `purpose`, repeated `files`, and matching repeated `file_requirements`. Staff report date ranges use inclusive `from` and `to` dates; volume additionally accepts `group_by=day`, `week`, or `month`.

Automated Django/DRF integration tests serve as the course brief's permitted Postman equivalent. Regenerate the checked-in contract from the repository root:

```powershell
& ".venv\Scripts\python.exe" "backend\manage.py" spectacular --validate --fail-on-warn --file "docs\openapi.yaml"
```
