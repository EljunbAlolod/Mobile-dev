# Student Documents Mobile

Flutter Android client for the Student Document Request, Processing, and Release Management System.

Run on an Android device with the API address supplied at build time:

```powershell
flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000/api/v1/
```

For USB debugging against a backend bound to the development computer, forward the port first:

```powershell
adb reverse tcp:8000 tcp:8000
```

Release builds accept a reachable HTTP or HTTPS address ending in `/api/v1/` and require the signing environment variables in [`../docs/deployment.md`](../docs/deployment.md).
