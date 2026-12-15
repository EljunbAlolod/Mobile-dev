# Capstone finals demo guide — Student Documents

Based on [Capstone Project 5 and the common requirements](../capstone-projects-finals.pdf), pages 1 and 6–9. **The mandatory live demo (page 9): submit one new request on Flutter, send it through DRF, show the persisted request in PostgreSQL through Django, process it on the web, then show the updated result on Flutter.** Record and use the same request number throughout.

## 1. Open the demo

| Where | Open on |
|---|---|
| [Records dashboard](http://127.0.0.1:8001/console/) · [Request queue](http://127.0.0.1:8001/console/requests/) · [Reports](http://127.0.0.1:8001/console/reports/) | Demo laptop browser |
| [Django admin](http://127.0.0.1:8001/admin/) · [Swagger API docs](http://127.0.0.1:8001/api/docs/) | Demo laptop browser |
| **Student Documents** signed ngrok release | Android over Wi‑Fi or mobile data; no USB tether needed |
| `https://fernlike-trench-stegosaur.ngrok-free.dev/api/v1/` | API address built into the ngrok APK; the browser console and admin are laptop-only |

The signed APK is `mobile\build\app\outputs\flutter-apk\student-documents-0.1.0-ngrok.apk` and has a checksum-verified copy under `C:\Users\USER\OneDrive\Student Documents Backup\`. It was installed on the demo OPPO CPH2735. Keep the laptop awake, plugged in, and online; PostgreSQL, both Waitress listeners, and ngrok must remain running. If the console and phone already work, skip to the accounts below.

### Start after a reboot

Start PostgreSQL if it is stopped. Open **three PowerShell windows**, each initially in `C:\Users\USER\Desktop\Mobile dev`. Run one block per window and keep the windows open. Do not run a second process on a port already in use by the demo.

**Window 1 — local web console and Django admin**

```powershell
Set-Location .\backend
$env:DJANGO_SETTINGS_MODULE = 'config.production'
$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1'
$env:DJANGO_USE_HTTPS = 'false'
$env:DJANGO_CSRF_TRUSTED_ORIGINS = 'http://127.0.0.1:8001'
& "..\.venv\Scripts\waitress-serve.exe" --listen=127.0.0.1:8001 --max-request-body-size=28311552 config.wsgi:application
```

**Window 2 — API-only upstream**

```powershell
Set-Location .\backend
$env:DJANGO_SETTINGS_MODULE = 'config.ngrok'
$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1,fernlike-trench-stegosaur.ngrok-free.dev'
$env:DJANGO_USE_HTTPS = 'true'
& "..\.venv\Scripts\waitress-serve.exe" --listen=127.0.0.1:8000 --url-scheme=https --max-request-body-size=28311552 config.wsgi:application
```

**Window 3 — ngrok**, at the repository root. The probe should show Django JSON `401` (`unauthenticated`); start ngrok once that succeeds.

```powershell
curl.exe --max-time 10 --include http://127.0.0.1:8000/api/v1/me/
& "$env:LOCALAPPDATA\Programs\ngrok\ngrok.exe" http http://127.0.0.1:8000 `
  --url=https://fernlike-trench-stegosaur.ngrok-free.dev `
  --inspect=false --traffic-policy-file ".\scripts\ngrok-api-policy.yml"
```

Check the web login and refresh the phone. To diagnose the public endpoint from a spare terminal, run `curl.exe --max-time 10 --include https://fernlike-trench-stegosaur.ngrok-free.dev/api/v1/me/`: the same JSON `401` means the API is up and requires sign-in. A public `404` for `/console/`, `/admin/`, and `/api/docs/` is expected. To stop a foreground setup, press **Ctrl+C** in the ngrok window first, then in the two Waitress windows.

## 2. Sign in with the demo accounts

| Role | Username | Where and why |
|---|---|---|
| Student | `2026-DEMO-001` | Flutter: profile, catalog, new request, tracking, and Inbox |
| Records personnel | `records.demo` | Web console: assigned work, verification, release, reports; Flutter: assigned queue |
| Administrator | `admin.demo` | Web console: assignment; Django admin: users, catalog, and read-only transaction evidence |

These are existing active demo accounts. Test each password before presenting. Use the project team's private password record. If necessary, an authorized administrator can change a demo password under **Django admin → Users → select the user → change password**. Use distinct browser profiles or sign out between Admin and Records. Two tabs in the same browser profile share a login.

There are no default passwords in the repository. If you forgot both web logins and have access to the demo laptop, run these from the repository root. Django prompts for each new password without displaying it:

```powershell
& ".\.venv\Scripts\python.exe" "backend\manage.py" changepassword admin.demo --settings=config.production
& ".\.venv\Scripts\python.exe" "backend\manage.py" changepassword records.demo --settings=config.production
```

**Browser-only warm-up:** Sign in to the web console, open **Request queue**, search `DR-2026-000013`, and open the result. Show its attachment, recorded release, actor/timestamp timeline, and its report date (`December 6, 2026`, Manila). Then use a new request for the live demo.

The full ngrok rehearsal is recorded as `DR-2026-000014` in the [acceptance register](test-results/acceptance.md). Its report date is December 9, 2026 (Manila).

## 3. Present a new request from submission to release

| Step | Do this | Point out |
|---|---|---|
| 1. Flutter student | Pick **Certificate of Enrollment**. Use **1** copy and purpose **Capstone demonstration**. In **Files**, choose `capstone-demo-only.pdf` from **Downloads** on the prepared phone (or use a one-page fake PDF under 5 MiB), then map it to **Valid school ID**. Submit. | Requirements, generated `DR-…` number, timestamp, and **Submitted**. |
| 2. Web administrator | Search the new number in the **Request queue**. Open it, inspect its details and attachment, then click **Assign** and select `records.demo`. If asked for PostgreSQL evidence, open the same number under **Django admin → Document requests**. | The saved record and assignment event; the staff assignee comes from an active Records account. |
| 3. Web Records | Open the assigned request and its PDF. Click **Start verification**, then **Confirm completeness** and tick **I confirm the requirements are complete**. Click **Mark ready for release** and enter `Collect at the demo Records counter. For demonstration only.` | **Under Verification → For Processing → Ready for Release** and the actor/time for each action. |
| 4. Flutter student | Refresh the same request and open **Inbox**. | **Ready for Release**, release instructions, and an in-app status update. |
| 5. Web release → Flutter | Click **Record release** as Records. Use recipient `Demo Student` and delivery method `In person - demo`. Refresh Flutter again. | **Released**, the date, recipient, delivery method, and matching timeline. |
| 6. Browser reports | Open **Dashboard** and **Reports**. Set **From** and **To** to include the submission and release dates in **Asia/Manila** time. Group by day and click **Run reports**. | Pending queue/status totals, submission volume, completions, and turnaround hours. Reports show aggregates; the request detail shows the individual transaction. |

**Ready for Release** means it is available for pickup or delivery. **Record release** logs the handover: enter who received it and how; the system records when it happened and changes the status to **Released**. In the live demo, use fake values for these fields.

**If the panel asks for a negative check:** Try the student form without the required file and show validation without creating a request. Before assignment, show that Records cannot open the new request's protected details even if a queue summary appears. To show rejection, make a separate fake request, assign it, start verification, then use **Reject request**. For the mobile staff view, show the assigned queue with the Records account after the main student walkthrough or on a second phone.

## 4. Finals evidence and handoff

- [ ] Record the live request number, date/time, device, HTTPS URL, APK version/hash, and expected vs. observed results in the [acceptance register](test-results/acceptance.md). Capture the submitted number, web timeline, final phone status, and report totals. Keep the USB-tether evidence as a fallback; do not present it as a new ngrok transaction.
- [ ] Package the [technical manuscript](manuscript.md), Django/DRF and Flutter source under Git, configuration examples and dependencies, signed APK, PostgreSQL models/migrations and non-sensitive sample records, [design and API documentation](README.md), test reports, and deployment/user instructions. See PDF pages 7–9 for the completion checklist, common requirements, package, and rubric.
- Use fake names, files, and accounts. The sample catalog is pending Records Office approval. The system manages requests and records release; it does not generate or change official academic records.
- Lead with the live workflow, then show architecture, ERD, Swagger/OpenAPI, and the test results as supporting evidence. Functional completeness (25%), backend/API (20%), and mobile (20%) together account for 65%; the live integrated transaction is mandatory regardless of the demo's separate 5% rubric weight.
