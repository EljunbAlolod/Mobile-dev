# User manual

## Student

1. Open **Student Documents** and sign in with the assigned account.
2. Select **New request** or **Catalog**, choose a document type, and read its requirements and guidelines.
3. Enter copies and purpose. Select **Files**, choose an accepted attachment, and map it to the requirement it satisfies.
4. Submit and retain the displayed request number.
5. Use **Requests** to review status, timeline, attachments, release instructions, and release record.
6. Use **Inbox** to read status and release-availability updates. Use **Profile** to view account information or sign out.

## Records personnel

1. Sign in through Flutter or `/console/`.
2. Open an assigned request and review its fields and protected attachments.
3. Start verification. Confirm completeness to continue processing, or reject a deficient request.
4. Mark a processed request ready and provide release instructions.
5. Record the recipient and delivery method when releasing the document.
6. Use the browser dashboard and reports for pending queues, volume, completion, and turnaround.

## Administrator

1. Use `/admin/` to manage accounts, student profiles, document types, and requirements.
2. Use the browser queue to assign an unassigned request to active Records personnel.
3. Use dashboard and reports for oversight and acceptance evidence.

## Troubleshooting

| Symptom | Check |
|---|---|
| Cannot connect | Confirm the phone and server share a reachable network, the server address is correct, Waitress is running, and the firewall allows the configured port. |
| Missing upload | Select an accepted file and map it to the named requirement. |
| Access denied | Confirm the account role and request assignment. |
| Session expired | Sign in again. |

## Demonstration operator

The retained release APK uses the verified USB-tether endpoint. Connect and authorize the phone, enable USB tethering, and run `scripts/usb-demo.ps1 -Action Start` from PowerShell before signing in. Use `-Action Status` to confirm the tether, Waitress, firewall, and HTTP checks. Run `-Action Stop` immediately after the demonstration to stop the server and remove the restricted firewall rule.

The local database contains fake acceptance users and requests `DR-2026-000012` and `DR-2026-000013`. Retain them as engineering evidence, but do not reuse demonstration credentials or data for real student operations. Official catalog requirements must be supplied and approved by the Records Office before operational adoption.
