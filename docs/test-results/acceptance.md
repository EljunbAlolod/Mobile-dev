# Acceptance register

## Completed engineering evidence

| Requirement area | Evidence |
|---|---|
| Django/DRF/PostgreSQL integration | [Backend results](backend.md) |
| Flutter Android behavior | [Mobile results](mobile.md) |
| OpenAPI/Swagger | [Generated schema](../openapi.yaml) and Swagger `/api/docs/` |
| Architecture, ERD, data dictionary, use cases, and wireframes | [Documentation index](../README.md) |
| Deployment and installation guidance | [Deployment guide](../deployment.md) |

## Final acceptance

The following requires the final reachable server and designated release key:

1. Start the deployed backend with PostgreSQL and persistent private attachment storage.
2. Install the signed release APK configured for the reachable server URL.
3. A student signs in through Flutter, selects a document type, submits a request and attachment, and receives a unique request number.
4. Confirm the request, attachment, and initial event in PostgreSQL or Django administration.
5. An administrator assigns the request through the Django web console.
6. Records personnel process the request through the Django web console and record its release.
7. Refresh Flutter and confirm status, notification, release instructions, and release record.
8. Confirm the dashboard and volume, completion, and turnaround reports include the transaction.
9. Record backend revision, server URL, APK version, signing identity reference, APK SHA-256, device, date, expected result, actual result, and evidence location.

## Physical integration evidence

On December 6, 2026, a physical Android integration transaction passed over a private USB-tether network:

| Item | Result |
|---|---|
| Device | OPPO CPH2735 (`ONTKGYEAY9JBJJ8T`) |
| Source revision | Final Git commit containing this acceptance record; its full hash is retained in the release-backup metadata |
| Backend | Waitress production process at transient URL `http://10.33.47.59:8000` |
| Database and storage | PostgreSQL with absolute private attachment storage |
| Installed app | Flutter `0.1.0` release APK configured for the tether endpoint |
| Release APK | 52,331,293 bytes; SHA-256 `613D3657453906ECCCFD786DFA13E08B60EB291436694F7F609626713C00CC83` |
| Signing identity | `CN=Student Documents Release, OU=Capstone Project, O=Student Documents, C=PH`; certificate SHA-256 `FDEB86009278EA217BE4C82B68AF961B4B0E58C41BB51FCC69A76FB4214DA5C9` |
| Student transaction | Submitted `DR-2026-000013` with one PDF attachment through the signed release APK |
| Browser workflow | Assigned by a demo administrator and processed through all Records console actions over deployed HTTP sessions with CSRF protection |
| Final Flutter result | Released status, five workflow notifications, release instructions, recipient, delivery method, attachment, and timeline displayed |
| Reports | The release transaction appears in volume, completion, and turnaround reports |

The release APK passed `apksigner verify` with APK Signature Scheme v2 and one RSA-3072 signer. The request, attachment, six events, release record, five notifications, and reports were also verified directly in PostgreSQL through the production Django settings. A preliminary debug-build transaction, `DR-2026-000012`, passed before the final release transaction.

**USB fallback:** the signed APK remains at `mobile/build/app/outputs/flutter-apk/app-release.apk`. The permanent key has a checksum-verified recovery copy outside Git, and its password must be retained separately.

## ngrok finals rehearsal — December 9, 2026

| Check | Observed result |
|---|---|
| Deployment | `https://fernlike-trench-stegosaur.ngrok-free.dev/api/v1/` forwarded to the API-only Waitress listener; the Django web console ran separately at `http://127.0.0.1:8001/console/`. |
| Source and artifact | Mobile source at `954cbc675bd57e0a190935d5008259c975ca59b0`; backend used that revision plus the local ngrok settings and URL configuration. Signed APK `0.1.0`, SHA-256 `473DDF352EE77C4B6964186644DEEAE96D57976F9EC8C4D6EB3F84EEAD84897F`, same release certificate as the USB build. |
| Live Flutter submission | On the OPPO CPH2735, a demo student submitted a new Certificate of Enrollment request with `capstone-demo-only.pdf`. The app showed `DR-2026-000014` and **Submitted**. The phone used cellular data without ADB reverse forwarding. |
| PostgreSQL persistence | Same request, one attachment mapped to **Valid school ID**, and initial history event confirmed before assignment. The stored PDF matched the demo fixture byte for byte. |
| Django web workflow | The demo administrator assigned `records.demo` and completed verification, completeness confirmation, and the ready transition in the web console. The assigned Records account recorded release. |
| Flutter after web updates | The same request showed **Ready for Release** after refresh, then **Released** with the release record after the final refresh. PostgreSQL retained six history events and five in-app notifications for the request. |
| Reports | PostgreSQL-backed report queries for December 9 (Manila) returned one Certificate of Enrollment submission, one completion, and a mean turnaround of 0.51 hours. |

This new request completed the mandatory cross-system rehearsal. For the live presentation, process a fresh request using the [finals demo guide](../demo-guide.md) and show the report totals in the browser.

## Vercel production verification — December 16, 2026

| Check | Observed result |
|---|---|
| Deployment | `https://mobile-dev-iota.vercel.app` — Vercel Python function (region `sin1`, framework preset via `backend/manage.py`, `config.vercel` WSGI settings), Neon PostgreSQL 18 `mobiledev` branch in `ap-southeast-1` via pooled endpoint, private Cloudflare R2 bucket `student-documents-private` for attachments. Source revision `bac64ac8077c615c4bdc6a4b16f691cca85968d7`. |
| Live API submission | `demo.student` submitted a Certificate of Enrollment request with a 702-byte demo PDF through `/api/v1/`; created `DR-2026-000015` (SUBMITTED, attachment 14). The downloaded bytes matched the source SHA-256 `4350F2AC1D5CA40AA31C51BD046D736F8636A45217420FD43FBC0BFA4BF810C9`. |
| Web workflow | `demo.admin` assigned `demo.records` in the web console; the Records account verified completeness, marked ready, and recorded release (`Demo Student`, `In person - demo`). |
| Final student/API result | `DR-2026-000015` showed **RELEASED** with release record, six timeline events (Created → Assigned → Under Verification → For Processing → Ready for Release → Released), and five inbox notifications (Asia/Manila timestamps). |
| Persistence | After a Vercel redeploy of the same commit, `/health/` returned ok (database ok), the request remained Released with six events, the attachment still downloaded hash-identical from R2, and Neon counts were unchanged (4 requests, 4 attachments). |
| Defect found and fixed | First upload attempt returned 500: the delegating `PrivateMediaStorage.save()` did not accept/forward `max_length` (reproduced locally). Fixed in `bac64ac` with a regression test (`docrequests.test_storage`); full backend suite then passed (134 tests). |
| Vercel APK (device) | Signed release APK configured for `https://mobile-dev-iota.vercel.app/api/v1/` built and installed on the OPPO CPH2735 (`adb install -r` Success, app launched). 52,331,293 bytes; SHA-256 `EF35D90720BE63D46F4F0E2C7C82480A3850E9E0CED1B4F9340840660047C603`; `apksigner verify` v2 with the same release certificate (`FDEB86…4C9`); Vercel URL embedded in all three ABIs. Copies: `student-documents-0.1.0-vercel.apk` in the build output and the OneDrive release backup (hash-identical); the earlier USB APK was backed up before the build overwrote `app-release.apk`. |
| Adviser downloads | The console login page links to `/download/apk/` and `/download/guide/` (R2 keys `releases/student-documents-0.1.0-vercel.apk` and `releases/student-documents-adviser-demo-guide.docx`). Both were downloaded from the live deployment and matched their local SHA-256 digests byte for byte. |

Notes: the database was restored from the verified local `pg_dump` before deployment (snapshot branch retained); migration `0007` (attachment size constraint 4 MiB) was applied to Neon. Fresh demo accounts (`demo.admin`, `demo.records`, `demo.student`) share a temporary demo password — rotate or disable them after the presentation.
