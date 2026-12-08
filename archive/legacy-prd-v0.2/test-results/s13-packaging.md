# S13 packaging and acceptance checklist

This is an evidence register, not a new pass result for prior slices. See the active [deployment guide](../../../docs/deployment.md) for current setup details.

## Local packaging verification — November 27, 2026

- Validated the generated OpenAPI document (25 paths) with `spectacular --validate --fail-on-warn`, and checked the documentation links and anchors.
- The PostgreSQL-backed suite passed 133 tests; Flutter passed 15 tests. The opt-in Flutter live API test was skipped during the default run. No model changes or pending migrations were detected.
- Verified that the `config.production` settings redirect plain HTTP to HTTPS and return HSTS and a Secure CSRF cookie when Django receives an HTTPS request from the configured proxy. Django's deployment check reported only the intentionally disabled HSTS subdomain and preload options.
- Verified that the Android release task rejects missing signing inputs and an HTTP API URL. A full build with a disposable signing key and `https://staging.example.invalid/api/v1/` produced an APK whose certificate passed `apksigner verify`. The test key and APK were removed after verification; the real staging APK has not been built.

## Remaining acceptance checks

| Check | Evidence / status |
|---|---|
| Backend workflow, catalog, API, and security | [S0](s0-verification.md), [S1](s1-accounts-auth.md), [S2](s2-catalog.md), [S3](s3-request-submission.md), [S4](s4-workflow.md), [S5](s5-attachments.md), [S6](s6-staff-queue-assignment.md), [S7](s7-release-record.md), [S8](s8-notifications.md), [S12](s12-hardening.md) |
| Reports and browser workflows | [S9](s9-reports.md), [S10](s10-web-console.md) |
| Local Flutter tests and physical Android workflow | [S11](s11-flutter.md), [S12 attachment check](s12-hardening.md#physical-android-attachment-check) |
| Direct Gallery and physical layout targets | Pending. Camera and Files image upload passed. Widget checks at 360×640 and 412×915 dp are documented in S12. |
| HTTPS deployment with persistent PostgreSQL and private uploads | Pending hosting and HTTPS URL. |
| DEP-1 deployed Postman run | Deferred. Record redacted run evidence when performed. |
| Gate 1 physical Android against deployed API | Pending. The local USB workflow passed; deployed check is separate. |
| Signed release APK against HTTPS (APP-9) | Build pipeline verified. Still needs the real HTTPS endpoint, the designated release key, and a physical Android run. |
| S14 deployed rehearsal, run 1 and run 2 | Pending. |

## Deployed rehearsal sequence

Run twice with separate fake data; record date, environment, app version, device, observed results and any deviations. Redact tokens and avoid personal records in captures.

1. On Android, submit a **Certificate of Grades** request with its required attachment. Verify the `201` and request number using Swagger, Postman, or an approved server record. Confirm request, attachment, and initial event rows in PostgreSQL.
2. In the browser console, find the request, claim or start verification, confirm completeness, and mark it ready with release instructions.
3. Refresh Android. Verify the student sees the ready status, instructions, and notification. Record the release in the console and verify the student sees the release record.
4. Show the dashboard and a turnaround report whose date range includes the release.
5. Demonstrate that another student cannot open the request. Submit a second request, reject it from verification, and verify the rejection reason is visible in Android.

## Release record fields to fill in

- Staging HTTPS base URL and backend source revision
- App version, signing identity reference, APK SHA-256 and storage location
- Physical device models, orientation and effective dp sizes
- Verified test routes, expected and actual results, and evidence file locations
