# S11 Flutter verification

Date: November 25, 2026

## Implementation

- Students can sign in, replace a temporary password, browse the catalog, submit requests with camera, gallery, or file attachments, track status, view the release record, read notifications, and update their contact number.
- Records personnel can switch between assigned and unassigned queues, claim a submission before opening its details, view private attachments, and perform actions available for the current status.
- The Android build stores tokens in secure storage. A protected HTTP 401 triggers one shared token-rotation attempt and one request retry. Logout removes the local session, and release builds require an HTTPS API URL.
- Request forms validate copies, purpose, file type and size, and required uploads. Server validation errors are shown alongside the corresponding fields. Data screens show loading, empty, connection, and other error states with retry.

## Results

| Check | Result |
|---|---|
| `flutter analyze --no-pub` | No issues |
| `flutter test --no-pub` | 12 tests passed; the live API check is opt-in |
| Opt-in Flutter client test against Django and development PostgreSQL | Passed |
| Android debug APK build | Passed; `mobile/build/app/outputs/flutter-apk/app-debug.apk` |
| `apksigner verify` | Passed; APK Signature Scheme v2 |
| Widget sizes | New-request form and validation checked at 360×640 and 412×915 dp |
| Physical Android smoke test | Passed for the student-to-release workflow on CPH2735 (Android 16) |

The live test used the real Dart API client and a disposable student, Records user, and document type. It submitted a required fake PDF via multipart, checked that unassigned staff could not open the detail or attachment, claimed the request, and recorded its release. The student then saw the status, release record, and notifications. Temporary accounts, data, and private files were cleaned up afterward.

To repeat the live test with disposable fixtures, set `S11_SMOKE_STUDENT`, `S11_SMOKE_RECORDS`, `S11_SMOKE_PASSWORD`, and `S11_SMOKE_TYPE` (a document type ID with one required upload), then run `flutter test --no-pub test/live_api_test.dart` from `mobile/` with the Django server listening on port 8000. Use fresh fake fixtures and clean them up when finished; the test creates and releases a request.

## Physical Android smoke test

- Installed and launched the debug APK on CPH2735 (Android 16, 720×1604 px at 320 dpi). USB reverse forwarding connected the app to the local Django API.
- Signed in as a fake student, opened the catalog and confirmed that submission without the required upload was blocked. Selected a fake two-page PDF from Android Files, mapped it to the required upload, and submitted request `DR-2026-000008`. Both PDF pages rendered in the app.
- Signed in as fake Records staff, found the request in the unassigned queue, claimed it, and opened the protected PDF. Confirmed completeness, used the prefilled pickup instructions, and recorded an in-person release.
- Signed back in as the student and saw the released status, pickup instructions, and release record. The inbox showed five unread notifications, including the release. Mark-all-read reduced the count to zero.
- Camera and Gallery entry points opened their Android activities. Camera cancellation returned to the form without adding an attachment. No photo was captured, and selecting a Gallery image was not verified.
- PostgreSQL showed one attachment, six events, and six notifications across both roles. The fake accounts, request, and files were removed after verification; the app was left on the sign-in screen.

## Pending verification

- The follow-up [S12 attachment check](s12-hardening.md#physical-android-attachment-check) verified Camera capture and uploading an existing image via Files. Direct selection via Gallery is still pending. No Android emulator is configured.
- DEP-1, the deployed Gate 1 phone check, Postman setup, and release APK verification against the deployed HTTPS API remain open.
