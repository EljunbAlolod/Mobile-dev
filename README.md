# Student Document Management System

A Django, Django REST Framework, PostgreSQL, and Flutter Android system for requesting, processing, and recording the release of academic documents.

The approved product requirements are in [the PRD](PRD%20Student%20Document%20Request,%20Processing,%20and%20Release%20Management%20System.md).

## Repository layout

- `backend/`: Django web console and DRF API
- `mobile/`: Flutter Android application
- `docs/`: generated API, testing, design, deployment, and user documentation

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

## Mobile setup

Requirements: Flutter 3.47.7 or a compatible stable version, Dart 3.13.5, Java 17, and the Android SDK.

```powershell
flutter pub get --directory "mobile"
flutter run --directory "mobile" --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1/
```

Use the development machine's LAN address instead of `10.0.2.2` when running on a physical Android device. Production release builds must use an HTTPS endpoint.

## Verification

```powershell
& ".venv\Scripts\python.exe" "backend\manage.py" check
& ".venv\Scripts\python.exe" "backend\manage.py" test
flutter analyze "mobile"
flutter test "mobile"
```

Applying migrations and running database-backed tests requires PostgreSQL. Repository data, screenshots, and fixtures must contain fake student records only.
