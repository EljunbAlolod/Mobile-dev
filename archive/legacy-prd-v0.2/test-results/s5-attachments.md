# S5 Attachments Verification

Date: November 21, 2026

## Acceptance coverage

- BR-4: request attachments accept PDF, JPG, JPEG, and PNG extensions case-insensitively; server-side signatures determine the canonical content type instead of trusting the client header.
- BR-4: a streaming upload handler stops any file above 5 MiB and any batch above five files before unbounded temporary storage is consumed. The service repeats these checks before persistence.
- BR-4: files use opaque UUID storage names under an environment-configurable private root with no public URL and restrictive `0600` file and `0700` directory modes.
- BR-4 and REQ-4: every catalog requirement marked `requires_upload` must have at least one associated file. Missing uploads return HTTP 400 and name each missing requirement.
- REQ-1: request creation accepts one `multipart/form-data` call with aligned repeated `files` and `file_requirements` values; a blank requirement value leaves that file unassociated.
- REQ-5: invalid extensions, mismatched content, truncated signatures, oversized files, excessive counts, foreign requirements, and misaligned arrays return HTTP 400 without saving a request, counter increment, event, attachment row, or private file.
- RBAC-5: the owning student receives the file, another student receives 404, an assigned records user and administrator may download, an unassigned or different records user receives 403, and anonymous access receives 401.
- Attachments can be added only during submission. Request mutation remains forbidden and no attachment-create route exists.
- Student create/detail responses expose safe attachment metadata only; storage names, paths, and URLs are never serialized.
- Database failures after storage writes and simulated partial storage failures both roll back PostgreSQL and remove the private files.

## Automated results

- Focused attachment and API suite: 15 tests passed after upload-stream hardening.
- Full PostgreSQL suite: 77 tests passed.
- Existing request, workflow, authentication, and catalog behavior remains green.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no schema validation errors.
- OpenAPI documents multipart binary arrays and PDF/JPEG/PNG download responses.
- `git diff --check`: no whitespace errors.

## Migration

`docrequests.0003_requestattachment` applied successfully to development PostgreSQL. It creates attachment metadata, a protected optional catalog-requirement relationship, request cascade behavior, and a database size constraint of 1 through 5,242,880 bytes.

## Live PostgreSQL API check

Temporary student accounts authenticated through the running API with JWTs. The owner submitted request `DR-2026-000002` using a real multipart PDF upload associated with the seeded `Valid school ID` requirement.

- The client deliberately declared the file as `image/png`; the server detected and stored `application/pdf`.
- PostgreSQL stored one attachment and its requirement association.
- Disk storage used an opaque path under `request-attachments/<request-id>/` through `PrivateMediaStorage`.
- The owner downloaded HTTP 200 and received all 41 original bytes.
- Another student received HTTP 404 for the same attachment.
- Request detail returned one safe metadata item with no URL.

The temporary users, JWT records, request, event, attachment row, and physical file were removed after verification. The consumed request number remains reserved by the yearly counter.

## Review note

S5 performs approved extension and content-signature checks. Full document parsing, malware scanning, and content-disarm processing are not specified by the PRD and remain deployment hardening considerations. Staff/admin download visibility is implemented now; S6 adds the corresponding permission-equivalent staff request detail endpoint.
