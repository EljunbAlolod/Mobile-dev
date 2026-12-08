# Deployment and APK packaging

The course brief requires an accessible backend, reliable phone-to-server connection, PostgreSQL, and an installable release APK. The project supports either HTTP on a controlled school/local network or HTTPS on a hosted server.

## Server configuration

1. Install Python, PostgreSQL, and the dependencies from `backend/requirements.txt`.
2. Copy `backend/.env.production.example` to `backend/.env` and set database credentials, a unique secret key, exact server/LAN addresses in `DJANGO_ALLOWED_HOSTS`, and an absolute persistent `PRIVATE_MEDIA_ROOT`. Set `DJANGO_SETTINGS_MODULE=config.production` in the process environment before running deployment commands.
3. For HTTP, keep `DJANGO_USE_HTTPS=false` and list the browser origin such as `http://192.168.1.20:8000` in `DJANGO_CSRF_TRUSTED_ORIGINS`. For HTTPS, terminate TLS at a reverse proxy, bind Waitress to a private or loopback address, block direct public access to Waitress, and set the trusted browser origin. Set `DJANGO_USE_HTTPS=true` and `DJANGO_TRUST_HTTPS_PROXY=true` only when the trusted proxy overwrites `X-Forwarded-Proto`; never trust client-supplied forwarding headers on a directly exposed server.
4. Run migrations, collect static files, and create an administrator:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.production"
& ".venv\Scripts\python.exe" "backend\manage.py" migrate --noinput
& ".venv\Scripts\python.exe" "backend\manage.py" collectstatic --noinput
& ".venv\Scripts\python.exe" "backend\manage.py" check --settings=config.production
& ".venv\Scripts\python.exe" "backend\manage.py" createsuperuser
```

5. Start the production WSGI server from `backend/`:

```powershell
& "..\.venv\Scripts\waitress-serve.exe" --listen=0.0.0.0:8000 --max-request-body-size=28311552 config.wsgi:application
```

Allow TCP port 8000 through the local firewall only for the intended network. Confirm the phone opens `http://SERVER-IP:8000/api/docs/`, and confirm `/console/` and `/admin/` from the demonstration laptop. Private attachment storage must not be exposed as a public directory.

## Release APK

Set these environment variables from the designated release keystore stored outside the repository:

| Variable | Meaning |
|---|---|
| `ANDROID_KEYSTORE_PATH` | Absolute keystore path |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password |
| `ANDROID_KEY_ALIAS` | Release key alias |
| `ANDROID_KEY_PASSWORD` | Release key password |

Build from `mobile/`, using the reachable HTTP or HTTPS endpoint:

```powershell
flutter pub get
flutter build apk --release --dart-define=API_BASE_URL=http://SERVER-IP:8000/api/v1/
```

Verify `build/app/outputs/flutter-apk/app-release.apk` with `apksigner verify --verbose`, record its SHA-256 digest, install it on the physical phone, and complete the [final acceptance transaction](test-results/acceptance.md#final-acceptance) without USB reverse forwarding.

## Verified USB-tether demonstration

The retained `0.1.0` release APK is configured for `http://10.33.47.59:8000/api/v1/`. It requires the laptop to receive `10.33.47.59` and the phone to receive `10.33.47.225` on its USB tether interface. From the repository root:

```powershell
& ".\scripts\usb-demo.ps1" -Action Start
& ".\scripts\usb-demo.ps1" -Action Status
& ".\scripts\usb-demo.ps1" -Action Stop
```

The controller requires an authorized ADB device and requests Windows elevation only when adding or removing the firewall rule. The rule permits TCP 8000 only from `10.33.47.225` to `10.33.47.59`, and Waitress rejects request bodies above 27 MiB. Runtime PID and log files are written under `%LOCALAPPDATA%\StudentDocumentsDemo`, outside the repository. Always run `Stop` when the demonstration ends.

If either tether address changes, do not weaken the script to accept an arbitrary interface. Update the ignored production environment, firewall scope, controller constants, and release endpoint together, then rebuild and re-sign the APK with the same permanent key.

## Release recovery backup

The permanent signing key is password-protected and stored outside Git. Back up the key, retained APK, and non-secret recovery metadata to the configured OneDrive folder with:

```powershell
& ".\scripts\backup-release.ps1"
```

The script compares SHA-256 digests after copying. It intentionally does not store the signing password. Keep that password separately in a password manager or offline recovery record. Losing either the permanent key or its password prevents compatible updates to the installed application.

## Data and service backups

Back up PostgreSQL with an authenticated `pg_dump` process and back up `PRIVATE_MEDIA_ROOT` in the same recovery window. Database and private-file backups form one logical snapshot: restoring only one side can leave attachment metadata without files or files without matching records. Store backups outside the repository, restrict access, test restoration in an isolated environment, and never use real student data in development or demonstration backups.
