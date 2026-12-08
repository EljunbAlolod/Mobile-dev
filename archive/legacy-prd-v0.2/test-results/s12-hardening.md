# S12 hardening verification

Date: November 26, 2026

## Account security

- A temporary-password account can sign in but can only use password change and logout on the authenticated API. Other protected API requests and token refresh return HTTP 403, with `error.details.must_change_password` identifying the restriction. The current database flag governs access, so existing tokens cannot bypass it.
- The web console and direct Django admin routes redirect temporary-password staff to the password-change page. Logout remains available.
- API, web console, and Django admin sign-in share a PostgreSQL-backed limit of five attempts per five minutes per normalized username and connection address. Further attempts return HTTP 429 with `Retry-After`. Another username on the same network is not blocked. Client-supplied forwarding headers are ignored; behind a reverse proxy, the connection address is the proxy's address unless the deployment supplies a verified peer address.
- The login limiter stores a keyed digest, counter, and expiration, rather than raw usernames or addresses. Expired windows are removed during sign-in processing.

## Privacy notice

- Flutter shows the notice before the main screens, after any required password change. It remembers acknowledgment on the device per account and API environment.
- The web console and Django admin prompt eligible staff before they can access protected screens. The web acknowledgment is account-wide and the form is CSRF-protected.
- The notice explains which records the system uses, their purpose, and who can access them. The wording is a draft for review by the adviser or school data protection officer before real student data is used.

## Verification

| Check | Result |
|---|---|
| PostgreSQL backend suite | 133 tests passed |
| Flutter suite | 15 tests passed; the opt-in live fixture test was skipped in the default suite |
| `flutter analyze --no-pub` | No issues |
| Migration `accounts.0004_account_hardening` | Applied to development PostgreSQL; no pending migrations or model drift |
| OpenAPI | Validated; login documents HTTP 429 and `Retry-After`, and refresh documents HTTP 403 |
| Android debug APK | Built and APK signature verified |
| Flutter layout checks | First-login privacy notice and new-request form tested at 360×640 and 412×915 dp |

The local development server was restarted with S12 and served the updated schema. Physical layout verification at the two target sizes is still pending.

## Physical Android attachment check

- Installed the S12 debug APK on the CPH2735 and reached the request form over USB after acknowledging the first-login privacy notice.
- **Camera:** Captured and accepted a disposable photo, mapped it to a required upload, and submitted it. The backend stored a valid JPEG on the request.
- **Files → Images:** Selected the blue-and-yellow test PNG, mapped it to a required upload, and submitted it. The stored bytes matched the test image exactly.
- **Gallery:** Android Photo Picker opened but did not show the test PNG, even though Android indexed it and Files could select it. Direct Gallery selection is still pending.
- Removed the fake account, requests, uploaded images, and staged test files. The phone was left on the sign-in screen.
