# PRD: Student Document Request, Processing, and Release Management System

Version 0.2 (approved for implementation) · Capstone Project 5 · Django, Django REST Framework, PostgreSQL, Flutter (Android) · November 20, 2026

Items tagged D1 to D14 are approved decisions listed in section 15.

## 0. How to use this PRD

This file is the single source of truth for the student and for any AI coding agent working in the repository.

- Read sections 5 to 9 before writing code. Build one slice at a time (section 14) and start the next only when the current one passes its tests.
- Do not add roles, statuses, fields, endpoints, or features that are not in this PRD. If something is missing or unclear, stop and ask, or add it to the open questions in section 15.
- Keep business rules in one service layer, `docrequests/services.py`. DRF views, web console views, and Django admin actions call it. None of them set a status directly.
- Write tests from the acceptance criteria (IDs such as WF-1). A slice is done when its tests pass, the OpenAPI schema is updated, and migrations apply cleanly to an empty database.
- When a decision changes, update this PRD first, then the code.
- Use fake data only. Never commit secrets or real student records.

## 1. Product summary

Draft problem statement (replace it after interviewing the records office): students have no single place to submit requests for academic documents, see the requirements, or check progress, and records personnel have no consistent queue, history, or turnaround data.

Objectives and how each is measured:

1. Digitize requests. Measure: every request created in the system has a unique number, a server timestamp, and a full history.
2. Provide DRF endpoints for submission, validation, and status updates. Measure: each workflow action has a documented endpoint with tests for valid, invalid, and unauthorized calls.
3. Provide a Flutter student interface. Measure: a student can read requirements, submit with attachments, and track status on a physical Android device against the deployed server.
4. Control verification, processing, assignment, and release. Measure: only the transitions in section 6 succeed, and every change records who, when, and why.
5. Generate statistics. Measure: dashboard and reports match hand-computed values on a fixed test dataset.

Success means the demonstration in section 13 passes and all critical functional and security tests pass.

## 2. Scope

In scope: roles and profiles; document catalog with requirements and guidelines; request submission (type, copies, purpose, attachments) with a unique request number and timestamp; verification and the section 6 workflow with a rejection path; staff assignment; tracking and history; in-app notifications; release recording; dashboard and reports in the web console; limited staff views in Flutter.

Out of scope, do not build: generating or editing official academic records (this project manages requests only); online payment, e-signatures, email, SMS, and push notifications; integration with any existing student information system; a student web portal and iOS; editing or cancelling a submitted request; reopening a closed request; courier tracking beyond a stored tracking number.

## 3. Roles and permissions

Every rule is enforced on the server. A student asking for another student record receives 404. Staff acting beyond their permission receive 403. Accounts are created by an administrator (single add or CSV import) with a temporary password that must be changed at first login \[D1\]. The student username is the student number.

- Student (Flutter only): view and update own contact number; view active document types; submit requests; view own requests, timeline, attachments, rejection reason, release instructions, and release record; read own notifications.
- Records personnel (Flutter staff views and web console): list all requests with summary fields; open full detail and attachments only for requests assigned to them; start verification on an unassigned request and become its assignee; confirm completeness, reject, mark ready, and record release on assigned requests; view reports \[D8\].
- Administrator (web console and Django admin): everything records personnel can do, on any request; assign and reassign; manage users, document types, and requirements; view all reports. Cannot edit history or reopen closed requests \[D13\].

## 4. Technical standards

- Backend: current Django LTS with a Python version it supports; PostgreSQL through psycopg; settings from environment variables; time zone Asia/Manila with timezone support on. Apps: `accounts`, `catalog`, `docrequests`, `notifications`, `reports`, `api`, `webconsole`.
- API: base path `/api/v1/`; JSON and multipart; SimpleJWT authentication \[D9\]; `drf-spectacular` for OpenAPI with Swagger UI at `/api/docs/`; `django-filter`; page-number pagination, 20 per page.
- Errors use one format everywhere: an `error` object with `code`, `message`, and `details`. Codes: `validation_error` (400), `unauthenticated` (401), `forbidden` (403), `not_found` (404), `invalid_transition` (409), `throttled` (429).
- Web: Django templates, Bootstrap 5, minimal JavaScript.
- Mobile: current stable Flutter, Android only. Proposed packages: `flutter_riverpod`, `go_router`, `dio`, `flutter_secure_storage`, `file_picker`, `image_picker`, `connectivity_plus`. Set the API address with `--dart-define=API_BASE_URL=`. Confirm current versions before pinning.
- Repository: `backend/`, `mobile/`, `docs/`. Pin all dependencies and provide `.env.example`.

## 5. Business rules

- BR-1 Request number is `DR-YYYY-NNNNNN` (year of submission, six-digit sequence restarting each year), generated inside the creating transaction from a locked counter row, with a unique constraint \[D10\].
- BR-2 Copies is a whole number from 1 to the `max_copies` of the document type, default 5 \[D5\].
- BR-3 Purpose is required, 3 to 255 characters.
- BR-4 Attachments are PDF, JPG, JPEG, or PNG, at most 5 MB each and 5 per request, checked by extension and file content. They are stored privately, served only through a permission-checked endpoint, and added only at submission. Each requirement marked `requires_upload` needs at least one file \[D3, D4\].
- BR-5 A submitted request cannot be edited or cancelled. Rejection is final and carries a reason; the student files a new request \[D2, D3\].
- BR-6 Only the assignee or an administrator can change status. Only an administrator can reassign.
- BR-7 Delivery methods are `IN_PERSON_SELF`, `IN_PERSON_REPRESENTATIVE`, and `COURIER_MAIL`. Representative pickup requires `representative_verified` to be true. A courier tracking number is optional. For courier or mail delivery, recipient type identifies the final addressee as the student or a representative \[D6\].
- BR-8 Notifications are in-app only \[D7\].
- BR-9 Students see Records Office as the actor on history entries. Staff and administrators see names \[D12\].
- BR-10 Released and Rejected are final.
- BR-11 Timestamps are set by the server, stored in UTC, and shown in Asia/Manila time.
- BR-12 Pending means any status except Released and Rejected. Turnaround is `released_at` minus `submitted_at` for Released requests. Reports give averages and medians in hours.

## 6. Workflow

Statuses: `SUBMITTED`, `UNDER_VERIFICATION`, `FOR_PROCESSING`, `READY_FOR_RELEASE`, `RELEASED`, `REJECTED`. Display names are Submitted, Under Verification, For Processing, Ready for Release, Released, and Rejected.

- T1 Create to SUBMITTED. Actor: student.
- T2 SUBMITTED to UNDER\_VERIFICATION. Actor: the assignee, any records personnel if the request is unassigned (who becomes the assignee), or an administrator.
- T3 UNDER\_VERIFICATION to FOR\_PROCESSING. Actor: assignee or administrator. Input: `completeness_confirmed` set to true, optional note.
- T4 UNDER\_VERIFICATION to REJECTED. Actor: assignee or administrator. Input: reason of at least 10 characters.
- T5 FOR\_PROCESSING to READY\_FOR\_RELEASE. Actor: assignee or administrator. Input: release instructions, prefilled from the document type default.
- T6 READY\_FOR\_RELEASE to RELEASED. Actor: assignee or administrator. Input: the release record.

Every transition writes an event (who, when, from, to, note) and a notification to the student in the same database transaction. Any other transition returns 409 `invalid_transition`. Assignment is separate from status: an administrator may assign or reassign any request that is not closed, and each change is logged.

## 7. Functional requirements and acceptance criteria

Authentication and access

- AUTH-1 Login with username and password returns access and refresh tokens, the role, and `must_change_password`. Wrong credentials return 401.
- AUTH-2 The access token lasts 30 minutes and the refresh token 7 days. Refresh tokens rotate and are blacklisted on logout. Tests use shortened lifetimes \[D9\].
- AUTH-3 A missing, invalid, or expired token returns 401 on every protected endpoint.
- AUTH-4 (Should) A user with a temporary password can call only change-password and logout. Login attempts are throttled.
- RBAC-1 A student requesting another student request or attachment receives 404.
- RBAC-2 Records personnel acting on, opening, or downloading from a request not assigned to them receive 403.
- RBAC-3 A student calling any staff, assignment, or report endpoint receives 403.
- RBAC-4 Only an administrator can assign or reassign.
- RBAC-5 Attachment download follows the same visibility as request detail.

Catalog

- CAT-1 Authenticated users list active document types with requirements and guidelines. Inactive types are hidden and cannot be requested.
- CAT-2 Administrators manage types and requirements in Django admin. Seed data: Certificate of Enrollment, Certificate of Grades, and Transcript of Records, with placeholder requirements until the records office confirms them \[D11\].

Submission

- REQ-1 A student submits document type, copies, purpose, and files in one multipart call.
- REQ-2 Success returns 201 with `request_number`, the server `submitted_at`, and status SUBMITTED.
- REQ-3 Request numbers stay unique when at least 20 submissions run concurrently.
- REQ-4 A missing required upload returns 400 naming the requirement.
- REQ-5 A disallowed type, oversize file, too many files, or content that does not match the extension returns 400 and saves nothing.
- REQ-6 Copies out of range or an empty purpose returns 400 with field errors.
- REQ-7 A CREATED event is recorded.

Workflow and assignment

- WF-1 Only the section 6 transitions succeed. Any other returns 409 and changes nothing.
- WF-2 A transition, its event, and its notification are saved in one transaction.
- WF-3 Rejection requires a reason of at least 10 characters, shown to the student.
- WF-4 Mark ready requires non-empty release instructions.
- WF-5 Release creates the release record and changes status in one transaction.
- WF-6 Closed requests accept no transition or assignment.
- WF-7 Events cannot be edited or deleted through the API, web console, or Django admin.
- ASG-1 An administrator can assign a request that is not closed to an active records personnel user (400 otherwise). The event is logged and the assignee is notified.
- ASG-2 Starting verification on an unassigned request assigns it to the actor.

Tracking, notifications, release

- TRK-1 Student detail returns status, timeline, rejection reason when rejected, release instructions when ready, and the release record when released.
- TRK-2 Staff detail adds staff names, the assignee, and attachments.
- NTF-1 The student is notified on every status change, including the rejection reason. Staff are notified on assignment.
- NTF-2 Users list their own notifications with an unread count, mark one or all as read, and cannot read anyone else notifications.
- REL-1 The release record stores release time, recipient name and type, delivery method, releasing staff, optional tracking number, remarks, and `representative_verified` (true for representative pickup).

Reports

- RPT-1 Current counts by status.
- RPT-2 Volume by day, week, or month and by document type for a date range.
- RPT-3 Average and median turnaround by document type for requests released in a date range.
- RPT-4 Rejection count and rate for a date range.
- RPT-5 All values match hand-computed results on a fixed test dataset.
- RPT-6 (Should) CSV export of each report.

## 8. Data model

- User (extends AbstractUser): `role` (`STUDENT`, `RECORDS`, `ADMIN`), `must_change_password`.
- StudentProfile: user (one to one), `student_number` (unique), program, year level, contact number.
- DocumentType: `code` (unique), name, description, guidelines, `max_copies`, `default_release_instructions`, `is_active`.
- DocumentRequirement: document type, label, description, `requires_upload`, sort order.
- RequestCounter: `year` (unique), `last_number`.
- DocumentRequest: `request_number` (unique), student, document type, copies, purpose, status, `assigned_to` (nullable), `submitted_at`, `verification_started_at`, `verification_completed_at`, `ready_at`, `released_at`, `rejection_reason`, `release_instructions`, created and updated times. Constraints: copies at least 1; status limited to the six values; rejection reason required when REJECTED; `released_at` required when RELEASED. Indexes on status, on student with submitted time, and on assignee with status.
- RequestAttachment: request, requirement (nullable), file, original name, content type, size, uploaded time.
- RequestEvent (append-only): request, event type (`CREATED`, `ASSIGNED`, `REASSIGNED`, `STATUS_CHANGED`, `RELEASE_RECORDED`), from status, to status, actor (nullable), note, created time.
- ReleaseRecord: request (one to one), released by, released time, recipient name, recipient type (`SELF`, `REPRESENTATIVE`), delivery method, `representative_verified`, tracking number, remarks.
- Notification: recipient, request (nullable), kind, title, body, created time, read time.

## 9. API contract

Base path `/api/v1/`. Every endpoint requires authentication except login and refresh.

- Auth and profile: `POST /auth/login/`, `POST /auth/refresh/`, `POST /auth/logout/`, `POST /auth/change-password/`, `GET` and `PATCH /me/` (contact number only).
- Catalog: `GET /document-types/`, `GET /document-types/{id}/`.
- Student requests: `POST /requests/` (multipart: `document_type`, `copies`, `purpose`, repeated `files`, and repeated `file_requirements` with one requirement id per file in the same order, blank if none); `GET /requests/` (own requests; filters `status`, `document_type`; newest first); `GET /requests/{id}/` (detail with timeline); `GET /requests/{id}/attachments/{attachment_id}/download/` (also used by staff, with the visibility check).
- Notifications: `GET /notifications/` (filter `unread=true`; includes unread count), `POST /notifications/{id}/read/`, `POST /notifications/read-all/`.
- Staff and administrator: `GET /staff/requests/` (filters `status`, `assigned` as `me` or `unassigned`, `document_type`, `submitted_from`, `submitted_to`, and `search` on request number, student number, or name); `GET /staff/requests/{id}/`; `POST /staff/requests/{id}/assign/` (administrator only, `assignee_id`); and `start-verification/`, `confirm-complete/`, `reject/`, `mark-ready/`, `release/` as POST actions under the same path.
- Reports: `GET /reports/queue/`, `/reports/volume/` (`from`, `to`, `group_by`), `/reports/turnaround/`, `/reports/rejections/`; `format=csv` is a Should.
- Every endpoint appears in the OpenAPI schema (`/api/schema/`) with request and response examples and error responses. Export a Postman collection to `docs/postman/`.

## 10. Flutter application

One app for students and staff; navigation after login depends on `role`. Administrators use the web console.

- Student screens: login; change password; home (active requests, unread count, new request); catalog with requirements; new request (type, copies, purpose, attach from camera, gallery, or files, with local checks matching BR-2 to BR-4); my requests with status filter; request detail (timeline, attachments, rejection reason, release instructions, release record); notifications; profile and logout.
- Staff screens: login; my queue (assigned to me, unassigned); request detail with attachment viewing; action buttons that match the current status; notifications.
- APP-1 Installs and runs on a physical Android device and an emulator.
- APP-2 Tokens are kept in secure storage and cleared on logout.
- APP-3 All data comes from the API. No hardcoded records.
- APP-4 Every screen has loading, empty, error, and offline states with retry.
- APP-5 A 401 triggers one refresh attempt, then returns to login with a session-expired message.
- APP-6 Server field errors appear beside the matching form fields.
- APP-7 Notifications refresh on app open, pull to refresh, and return to foreground \[D7\].
- APP-8 No layout overflow at 360 by 640 dp and 412 by 915 dp.
- APP-9 The release APK works against the deployed HTTPS backend.

## 11. Web console

Pages: login; dashboard (counts by status, assigned to me, oldest pending, average turnaround); queue with filters and search; request detail with attachments, timeline, and the actions allowed for the current status and role; assignment (administrator); release form; reports with date filters. User, document type, and requirement management use Django admin, with events and release records read-only.

- WEB-1 Actions not allowed for the status or role are hidden and also rejected by the server.
- WEB-2 CSRF protection is on, with session login and logout.
- WEB-3 Queue pages are paginated.

## 12. Security, privacy, and testing

- HTTPS in production; DEBUG off; secrets and credentials from the environment; ALLOWED\_HOSTS set; password validators on; Android release builds use HTTPS only.
- Object-level checks on every endpoint. Attachments are never served from public URLs. No personal data in logs.
- Fake data only in the repository, demos, and screenshots. Show a privacy notice on first login and collect only what processing needs. Check Data Privacy Act of 2012 (RA 10173) requirements with the adviser or the school data protection officer.
- Backend tests (Django test runner or pytest-django with the DRF test client): authentication and expiry; every role against every endpoint group; every BR and REQ rule with valid and invalid input; every valid transition and every invalid pair; atomic event and release writes; 20 concurrent submissions; notifications and assignment; reports on a fixed dataset; attachment access control.
- Flutter tests: widget tests for login, new request validation, and the state screens, plus manual end-to-end evidence on a physical device.
- Save test output and the Postman run in `docs/test-results/`.
- Traceability to the course checklist: authentication and permissions (AUTH, RBAC); profile and catalog (CAT, `/me/`); request creation, attachments, unique number (REQ, BR-1 to BR-4); verification and transitions (WF); assignment and history (ASG, WF-7); tracking and notifications (TRK, NTF); release (REL); dashboard and reports (RPT, section 11); Flutter workflows (section 10); tests (this section); deployment and demonstration (sections 13 and 14).

## 13. Mandatory demonstration script

1. On a physical Android device, a student logs in and submits a Certificate of Grades request with the required attachment.
2. Show the 201 response in Swagger, Postman, or the server log, with the request number.
3. Show the new rows (request, attachment, event) in PostgreSQL.
4. Records personnel log in to the web console, find the request, start verification, confirm completeness, and mark it ready with release instructions.
5. The student refreshes Flutter and sees the new status, the notification, and the release instructions.
6. Staff record the release. The student sees Released and the release record.
7. Show the dashboard and turnaround report including this request.
8. Show a permission failure: one student cannot open another student request.
9. Show a rejection on a second request, with the reason visible in Flutter.

## 14. Build slices

Each slice is done when its tests pass, the OpenAPI schema is updated, migrations apply cleanly, and nothing outside this PRD was added.

- S0 Scaffold: repository layout, settings, PostgreSQL connection, `.env.example`, empty apps, Flutter project, README. Done when the backend runs, `/api/docs/` loads, and the Flutter app launches.
- S1 Accounts and auth: AUTH-1 to AUTH-3, RBAC-3.
- S2 Catalog: CAT-1, CAT-2.
- S3 Submit a request without files: BR-1 to BR-3, REQ-2, REQ-3, REQ-6, REQ-7, RBAC-1, `GET /requests/`.
- DEP-1 First deployment: HTTPS server with PostgreSQL, Postman run against it, phone can reach `/api/docs/`. Do this early.
- S4 Workflow service and transitions: WF-1 to WF-4, WF-6, WF-7, ASG-2, with a minimal release record so release works.
- Gate 1, Flutter thin slice: login, catalog, submit, my requests, and request detail on a physical device against the deployed server. Staff change the status through Postman or Django admin and the student sees it.
- S5 Attachments: REQ-4, REQ-5, RBAC-5, BR-4.
- S6 Assignment and staff queue API: ASG-1, RBAC-2, RBAC-4, TRK-2.
- S7 Release record completion: REL-1, WF-5.
- S8 Notifications: NTF-1, NTF-2.
- S9 Reports API: RPT-1 to RPT-5.
- S10 Web console: section 11.
- S11 Full Flutter: section 10.
- S12 Hardening: AUTH-4, privacy notice, remaining tests, physical-device checks at two screen sizes.
- S13 Documentation and packaging: SRS, use cases, architecture diagram, ERD, data dictionary, wireframes, API reference, deployment guide, user manual, test records, release APK, manuscript chapters.
- S14 Rehearsal: run the section 13 script twice, end to end, on the deployed system.

## 15. Approved decisions

These decisions were approved for implementation on November 20, 2026.

- D1 Accounts are created by an administrator with a temporary password and forced change. Alternative: self-registration checked against the student number.
- D2 Rejection is final with a reason. Alternative: return the request to the student to complete.
- D3 No editing, cancelling, or adding files after submission.
- D4 Files: PDF, JPG, JPEG, PNG; 5 MB each; 5 per request.
- D5 Copies from 1 to 5 per document type.
- D6 Delivery methods: in person (student), in person (representative), courier or mail.
- D7 Notifications are in-app and fetched on open, pull to refresh, and return to foreground.
- D8 Records personnel see the whole queue summary but open detail only for assigned requests.
- D9 SimpleJWT with a 30-minute access token and a 7-day rotating refresh token. Chosen because the built-in DRF token does not expire, which does not fit the expired-session requirement.
- D10 Request number DR-YYYY-NNNNNN, sequence restarting each year.
- D11 Document types and requirements are placeholders until the records office confirms them.
- D12 Students see Records Office, not staff names.
- D13 Administrators cannot reopen closed requests.
- D14 No student web portal.

Open questions to answer from the actual records office: the current process and its pain points, the real requirements for each document, the claim hours and location text for release instructions, and whether any fee or processing time limit applies.
