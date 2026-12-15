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

## Mobile API over ngrok

Use this setup for fake demonstration data. Get the account's stable HTTPS domain from the [ngrok Domains dashboard](https://dashboard.ngrok.com/domains). Install the [Windows ngrok agent](https://ngrok.com/download/windows) and configure its authtoken locally using the [ngrok dashboard instructions](https://dashboard.ngrok.com/get-started/your-authtoken). Codex MCP login is separate from agent authentication.

Run the following in PowerShell from `backend/`, replacing `YOUR-DOMAIN` with the exact hostname (no scheme or path):

```powershell
$env:DJANGO_SETTINGS_MODULE = 'config.ngrok'
$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1,YOUR-DOMAIN'
$env:DJANGO_USE_HTTPS = 'true'
& "..\.venv\Scripts\waitress-serve.exe" --listen=127.0.0.1:8000 --url-scheme=https --max-request-body-size=28311552 config.wsgi:application
```

In a second PowerShell window at the repository root, check the upstream before starting the tunnel:

```powershell
curl.exe --max-time 10 --include http://127.0.0.1:8000/api/v1/me/
ngrok http http://127.0.0.1:8000 --url=https://YOUR-DOMAIN --inspect=false --traffic-policy-file ".\scripts\ngrok-api-policy.yml"
```

The local probe should return Django's JSON `401` because no credentials were supplied. Check `https://YOUR-DOMAIN/api/v1/me/` with the same `curl.exe` flags and expect the same response. Check `/admin/`, `/console/`, and `/api/docs/` on that domain and expect `404`. The ngrok policy requires HTTPS, blocks non-API paths, and limits authentication requests per client IP. The upstream is bound to loopback and has only API routes; no inbound firewall rule is needed.

To use the Records console on the laptop, start a separate Waitress process in `backend/` with `DJANGO_SETTINGS_MODULE=config.production`, `DJANGO_ALLOWED_HOSTS=127.0.0.1`, `DJANGO_USE_HTTPS=false`, `DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8001`, and `--listen=127.0.0.1:8001 --max-request-body-size=28311552`. Open `http://127.0.0.1:8001/console/`. Do not connect that listener to ngrok.

Build the mobile app with `--dart-define=API_BASE_URL=https://YOUR-DOMAIN/api/v1/` and the release signing inputs below. Preserve the verified USB APK before building to the same output directory. To take the API offline, press **Ctrl+C** in the ngrok window, then stop the Waitress process or processes. The laptop and both the tunnel and API processes must remain running for the mobile app to connect.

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

## Render + Neon deployment (adviser access)

Target architecture: one paid Render web service in Singapore runs the full Django application (Gunicorn → `config.wsgi`, WhiteNoise static files, `/console/`, `/admin/`, and `/api/v1/`) with PostgreSQL on Neon (pooled endpoint, SSL) and private uploads on a Render persistent disk mounted at `/var/data`. The Blueprint is [`render.yaml`](../render.yaml) at the repository root with `rootDir: backend`. Do in this order: **Neon → backup/restore → approved Git push → Render Blueprint → seed files → reset passwords → verify.** Never paste real secrets into Git, chat, screenshots, or this repository.

### 1. Create the Neon database

1. In the Neon console, create a project in the **Singapore (ap-southeast-1)** region — closest to both Render Singapore and the adviser — with the latest PostgreSQL version offered. The local schema uses only standard objects plus the default `plpgsql` extension.
2. Before importing anything, create a branch/restore point if the dashboard offers one; it is the rollback point for the import.
3. Open the project's **pooled** connection string and split it into parts for later: host (contains `-pooler`), port `5432`, database name, username (Neon usernames may include an `@endpoint` suffix — copy exactly), and password. Store them in a password manager.

### 2. Back up the local database and private files

Run from the repository root in PowerShell. Backups stay **outside** the repository and contain password hashes — restrict access and delete them after verification is complete and approved.

```powershell
$PgBin = "C:\Program Files\PostgreSQL\18\bin"
$BackupDir = "$env:USERPROFILE\student-documents\backups\neon-migration"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$env:PGPASSWORD = "<local DB password from backend\.env>"
& "$PgBin\pg_dump.exe" -h localhost -p 5432 -U student_documents -d student_documents -Fc -f "$BackupDir\student_documents.dump"
& "$PgBin\pg_restore.exe" -l "$BackupDir\student_documents.dump" | Select-Object -First 5
Get-FileHash "$BackupDir\student_documents.dump" -Algorithm SHA256
Copy-Item -Recurse -Force "$env:USERPROFILE\student-documents\private-media" "$BackupDir\private-media"  # adjust if PRIVATE_MEDIA_ROOT in backend\.env differs
Remove-Item Env:PGPASSWORD
```

Record the current local counts for later comparison (`accounts_user`, `catalog_documenttype`, `docrequests_documentrequest`, `docrequests_requestattachment`).

### 3. Restore into Neon

```powershell
$PgBin = "C:\Program Files\PostgreSQL\18\bin"
$env:PGPASSWORD = "<Neon password>"
& "$PgBin\pg_restore.exe" --clean --if-exists --no-owner --no-privileges `
  -h "<Neon pooled host>" -p 5432 -U "<Neon username>" -d "<Neon database>" `
  "$env:USERPROFILE\student-documents\backups\neon-migration\student_documents.dump"
Remove-Item Env:PGPASSWORD
```

Verify with `psql.exe` against Neon (same host/user/database): row counts for `accounts_user`, `catalog_documenttype`, `docrequests_documentrequest`, `docrequests_requestattachment`, and `docrequests_releaserecord` must match the local counts from step 2. If the restore reports PostgreSQL-version errors, stop, keep the pre-import Neon branch for rollback, and use the fallback: deploy once against the empty Neon database so migrations create the schema, then `pg_restore --data-only --no-owner --no-privileges` into it — only with explicit approval.

### 4. Push and create the Render service

1. Commit the deployment preparation (including earlier uncommitted work, if approved) and push `main`. Render deploys only what is on GitHub.
2. In the Render Dashboard choose **New → Blueprint**, select this repository and branch `main`. Render reads `render.yaml`, prompts for every `sync: false` variable, and shows the service plan (**0.5c-512mb**, Singapore), the 1-instance limit required by the persistent disk, and disk pricing — confirm the cost before applying.
3. Fill the prompted variables exactly:

   | Variable | Value |
   |---|---|
   | `DJANGO_SECRET_KEY` | Fresh secret, at least 50 characters. Generate locally with `& ".venv\Scripts\python.exe" -c "import secrets; print(secrets.token_urlsafe(64))"` and paste only into Render. Do not reuse the local `.env` secret. |
   | `DJANGO_ALLOWED_HOSTS` | The exact `*.onrender.com` hostname shown for the new service |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<that hostname>` |
   | `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | The Neon pooled-connection parts from step 1 |

   All other variables (production settings, HTTPS/proxy flags, `DB_SSLMODE=require`, `PRIVATE_MEDIA_ROOT=/var/data/private-media`, Python 3.14.10) are preset in `render.yaml`.
4. Apply the Blueprint. The first deploy installs requirements, runs `collectstatic`, runs migrations as the pre-deploy command, then starts Gunicorn. A `RuntimeError` naming a missing variable in the logs means step 3 is incomplete — fix the dashboard value and redeploy.

### 5. Seed the private attachment files onto the disk

Database restore does not move files. List the stored relative paths locally (`SELECT file FROM docrequests_requestattachment ORDER BY id;` → `request-attachments/<request-id>/<uuid>.<ext>`), then copy each file from the local `PRIVATE_MEDIA_ROOT` to the same relative path under `/var/data/private-media` on the service using the SSH/SCP access details shown for the paid service in the Render Dashboard (create the target folders first in the Render Shell). Verify in the Render Shell with `ls -l` and by downloading an attachment from a migrated request in the web console. If SSH copy is unavailable, create a fresh production transaction through the app instead and record the historical files as not seeded; do not claim file migration is complete until a migrated attachment downloads successfully.

### 6. Reset production passwords and create the adviser account

In the Render Shell (`/opt/render/project/src/backend`):

```sh
python manage.py showmigrations   # every migration must show [X]
python manage.py changepassword admin.demo
python manage.py changepassword records.demo
python manage.py changepassword 2026-DEMO-001
python manage.py createsuperuser  # adviser account, e.g. adviser.demo; role is auto-assigned ADMIN
```

Passwords are typed only into that shell. Do not run the test suite against the production database credentials.

### 7. Verify before announcing the URLs

- `GET https://<service domain>/health/` returns `{"status": "ok", "database": "ok"}`.
- Web console login/dashboard/queue/reports and Django admin load; static CSS loads (WhiteNoise).
- Adviser (ADMIN) can open admin and assign; Records sees only assigned requests (check an unassigned/foreign request is denied).
- API: `GET /api/v1/me/` returns JSON `401` unauthenticated and succeeds with a student token; submit one fake request with an attachment from Flutter or `curl`, then download it.
- CSRF: login and workflow POST forms succeed over HTTPS.
- Persistence: redeploy from the Dashboard and confirm Neon records and a disk attachment still load.
- Logs show no repeated errors; `git ls-files` confirms `.env` files are untracked.

Rollback: use **Deploys → Rollback** in Render for code, and the pre-import Neon branch/restore point for data. The local database and local ngrok/USB demo setup are untouched by this deployment.

### Flutter production build (only when explicitly requested)

No Flutter code change is needed. Build with the Render API as a dart-define, preserving the existing signed outputs, then verify and install-test the APK:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://<service domain>/api/v1/
```

If a custom domain is later added to the Render service, update `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` in the Render Dashboard to include it and redeploy.

## Vercel deployment (alternative to Render)

Vercel's native Django support detects `backend/manage.py`, reads `DJANGO_SETTINGS_MODULE`, resolves the WSGI entrypoint, runs `collectstatic` automatically, and serves static files from its CDN. The committed configuration is `backend/vercel.json` plus `backend/config/vercel.py` (production settings with WSGI forced and S3-compatible private storage). `render.yaml` is preserved untouched as the Render rollback path; the ngrok local demo is unrelated and unchanged.

Key platform differences from Render, already handled in code:

- **Filesystem:** Vercel functions are read-only except ephemeral `/tmp`, so private attachments use a private **Cloudflare R2** bucket through `docrequests.storage.PrivateMediaStorage` when `PRIVATE_STORAGE_BACKEND=s3`. Database file keys (`request-attachments/<request-id>/<uuid>.<ext>`) are unchanged; downloads remain behind the existing authorized views. Local and Render deployments keep the filesystem backend by default.
- **Upload size:** Vercel Functions reject request bodies over 4.5 MB. Attachment validation therefore caps each file and the cumulative multipart total at 4 MiB (`docrequests.constants.MAX_ATTACHMENT_SIZE` / `MAX_TOTAL_ATTACHMENT_SIZE`, enforced in the upload handler and services, with migration `0007` for the size constraint).
- **Database:** use the Neon **pooled** endpoint through the discrete `DB_*` variables and set `DB_CONN_MAX_AGE=0` (serverless-friendly; the default remains `60` elsewhere). The restored `mobiledev` database is shared — do not re-restore or reset it for Vercel.
- **Migrations:** Vercel does not run migrations. Apply them manually against Neon only with approval, e.g. locally with production env vars pointing at Neon (`DJANGO_SETTINGS_MODULE=config.vercel` plus the pooled `DB_*` values in that shell only).
- **Deployments:** production-only is intentional. Set env vars in **Production** scope only and disable preview deployments in the Vercel project settings; preview hostnames cannot be wildcarded in `DJANGO_ALLOWED_HOSTS`/`DJANGO_CSRF_TRUSTED_ORIGINS` under the production checks.

### Vercel operator steps (approval-gated, in order)

1. Create a **private** Cloudflare R2 bucket and an API token scoped to that bucket (Object Read & Write). Never commit these values.
2. Copy existing private files into the bucket preserving keys, from the verified local backup `private-media` folder (3 files), e.g. with `rclone copy`/`aws s3 cp --recursive` against the R2 S3 endpoint — approval first; local originals are kept.
3. In Vercel, import this repo with **Root Directory `backend`** and set Production env vars: `DJANGO_SETTINGS_MODULE=config.vercel`, a fresh `DJANGO_SECRET_KEY`, exact production `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS=https://<project>.vercel.app`, `DJANGO_USE_HTTPS=true`, `DJANGO_TRUST_HTTPS_PROXY=true`, pooled Neon `DB_HOST/DB_NAME/DB_USER/DB_PASSWORD` with `DB_PORT=5432`, `DB_SSLMODE=require`, `DB_CONN_MAX_AGE=0`, and `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL=https://<cloudflare-account>.r2.cloudflarestorage.com`, `AWS_S3_REGION_NAME=auto`. `PRIVATE_MEDIA_ROOT` defaults to `/tmp/...` in `config.vercel` and needs no value.
   - `DATABASE_URL` is not required by this app on Vercel (discrete `DB_*` vars by design); if present in the environment it is ignored.
4. Deploy production. Vercel runs `collectstatic` at build; there is no Gunicorn, disk, or pre-deploy migrate step.
5. Verify: `GET /health/` returns ok; console/admin login over HTTPS; API JWT login; submit one fake request with an attachment (total under 4 MiB) and download it; redeploy and confirm Neon records and the R2 attachment persist.
6. Flutter production APK (only when explicitly requested): build with `--dart-define=API_BASE_URL=https://<project>.vercel.app/api/v1/` as in the Render section. No Flutter code change is needed.

Hobby-plan note: quotas (300 s function duration, 2 GB memory, 100 GB transfer) are ample for adviser testing, but Hobby is intended for personal/non-commercial use; upgrade to Pro only if eligibility or team features require it — no paid resources are created by this runbook.

#### Adviser download buttons (login page)

The web console login page links to two public downloads streamed from the private R2 bucket: `GET /download/apk/` and `GET /download/guide/`, serving objects `releases/student-documents-0.1.0-vercel.apk` and `releases/student-documents-adviser-demo-guide.docx` in `student-documents-private`. To publish a new build: build the signed APK with the Vercel dart-define, verify it (signature, embedded URL, hash), upload it and the generated guide (`scripts/generate_adviser_guide.py` → `docs/student-documents-adviser-demo-guide.docx`) to those exact R2 keys with a bucket-scoped token from a local terminal (values never committed), then verify both links on the deployed login page. The APK itself is not committed to Git; it also lives in the local build output and the OneDrive release backup.
