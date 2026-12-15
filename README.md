# Student Document Management System

A Django, Django REST Framework, PostgreSQL, and Flutter Android system for requesting, processing, and recording the release of academic documents.

The approved product requirements are in [the PRD](PRD%20Student%20Document%20Request,%20Processing,%20and%20Release%20Management%20System.md).

See the [documentation index](docs/README.md) for the SRS, architecture, user manual, API reference, and deployment guide.

Start with the [capstone finals demo guide](docs/demo-guide.md) for the signed Android release over ngrok, the local Records console, and the live transaction. The verified USB-tether setup is a fallback. Retained acceptance records contain fake data only.

## Repository layout

- `backend/`: Django web console and DRF API
- `mobile/`: Flutter Android application
- `docs/`: active API, testing, design, deployment, and user documentation
- `archive/`: historical material from superseded requirements

## Backend setup

Requirements: Python 3.14 and PostgreSQL 18.

```powershell
python -m venv .venv
& ".venv\Scripts\python.exe" -m pip install --requirement "backend\requirements.txt"
Copy-Item "backend\.env.example" "backend\.env"
```

Set a unique `DJANGO_SECRET_KEY` and the local PostgreSQL credentials in `backend/.env`, then run:

```powershell
& ".venv\Scripts\python.exe" "backend\manage.py" migrate
& ".venv\Scripts\python.exe" "backend\manage.py" runserver
```

Swagger UI is available at `http://127.0.0.1:8000/api/docs/`. The OpenAPI schema is at `http://127.0.0.1:8000/api/schema/`.

Records personnel and administrators can sign in to the web console at `http://127.0.0.1:8000/console/`. Use Django admin at `/admin/` to manage users and catalog entries.

Backend tests use a separate `test_student_documents` database owned by the restricted application role. Create it once as the PostgreSQL administrator, then preserve it between runs with `--keepdb`:

```sql
CREATE DATABASE test_student_documents OWNER student_documents ENCODING 'UTF8';
```

## Mobile setup

Requirements: Flutter 3.47.7 or a compatible stable version, Dart 3.13.5, Java 17, and the Android SDK.

```powershell
Set-Location -LiteralPath "mobile"
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1/
```

For a USB-connected Android phone, start the local Django server, run `adb reverse tcp:8000 tcp:8000`, then run `flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000/api/v1/` from `mobile/`. Release builds accept a reachable HTTP or HTTPS URL ending in `/api/v1/` and require the release-signing environment variables documented in the [deployment guide](docs/deployment.md).

## USB demo controls

The retained release APK targets `http://10.33.47.59:8000/api/v1/`. Connect and authorize the Android phone, enable USB tethering, then manage the restricted demonstration server from the repository root:

```powershell
& ".\scripts\usb-demo.ps1" -Action Start
& ".\scripts\usb-demo.ps1" -Action Status
& ".\scripts\usb-demo.ps1" -Action Stop
```

`Start` validates the exact laptop and phone tether addresses, runs the production Django check, creates an inbound rule limited to the tethered phone, starts Waitress, and verifies HTTP 200 from both devices. `Stop` terminates only the recorded Waitress process and removes the temporary firewall rule.

## Verification

```powershell
& ".venv\Scripts\python.exe" "backend\manage.py" check
& ".venv\Scripts\python.exe" "backend\manage.py" test accounts api catalog docrequests notifications reports webconsole --keepdb --noinput
flutter analyze "mobile"
flutter test "mobile"
```

Applying migrations and running database-backed tests requires PostgreSQL. Repository data, screenshots, and fixtures must contain fake student records only.
