# Flutter verification

**Date:** December 6, 2026

- `flutter analyze --no-pub`: no issues.
- `flutter test --no-pub`: **13 tests passed**.
- One opt-in live API test was skipped because disposable server fixture credentials were not supplied.
- Tests cover secure session rotation and expiry, logout during network failure, attachment validation and multipart construction, sign-in, student request validation at 360x640 and 412x915 dp, resource states, Records assigned queue and workflow actions, simplified release submission, and rejection.
- Android release configuration accepts HTTP or HTTPS `/api/v1/` endpoints and requires explicit release signing credentials.
- A preliminary release APK built successfully against `http://127.0.0.1:8000/api/v1/` with a disposable verification key and passed `apksigner verify`. The disposable key and APK were removed afterward, and the permanent-key release artifact below supersedes that smoke build.
- A debug APK configured for `http://10.33.47.59:8000/api/v1/` was installed on physical device CPH2735 over USB tethering. Student sign-in, multipart PDF submission, request tracking, five workflow notifications, released status, release instructions, and release-record display passed for `DR-2026-000012`.
- The retained `0.1.0` release APK was built for the tether endpoint with the permanent RSA-3072 project key, passed APK Signature Scheme v2 verification, and was installed on CPH2735. Release-build request `DR-2026-000013` passed multipart submission, refresh, five notifications, released status, release instructions, release record, attachment, and timeline checks without Flutter or Android runtime errors. APK SHA-256: `613D3657453906ECCCFD786DFA13E08B60EB291436694F7F609626713C00CC83`.

## ngrok HTTPS verification — December 9, 2026

- A separate `0.1.0` release APK embedded the ngrok HTTPS API URL, passed signature verification with the same release certificate, and was installed as an update on the OPPO CPH2735. APK SHA-256: `473DDF352EE77C4B6964186644DEEAE96D57976F9EC8C4D6EB3F84EEAD84897F`.
- With a validated cellular connection and no ADB reverse forwarding, the app displayed the demo request list and the released request `DR-2026-000013`.
- The initial authenticated HTTPS API check retrieved that request's release record and downloaded its PDF; the PDF matched private storage byte for byte.
- The follow-up [finals rehearsal](acceptance.md#ngrok-finals-rehearsal--december-9-2026) submitted a new request, `DR-2026-000014`, with a fake PDF over ngrok. After processing in Django web, the phone displayed **Ready for Release**, then **Released** and the release record.
