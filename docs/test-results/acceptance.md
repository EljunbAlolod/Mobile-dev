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

**Current status:** all final acceptance steps pass on the controlled USB-tether deployment. The signed APK remains at `mobile/build/app/outputs/flutter-apk/app-release.apk`; the permanent key has a checksum-verified recovery copy outside Git, and its password must be retained separately before distribution.
