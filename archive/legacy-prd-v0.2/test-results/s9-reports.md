# S9 Reports API Verification

Date: November 22, 2026

## Acceptance coverage

- RPT-1: the queue report returns current counts for all six statuses, total requests, and pending requests. Pending includes every status except `RELEASED` and `REJECTED`.
- RPT-2: volume uses the inclusive Asia/Manila `submitted_at` cohort and groups sparse results by document type and day, Monday-based week, or month.
- RPT-3 and BR-12: turnaround includes only requests currently marked `RELEASED` whose `released_at` falls in the inclusive Asia/Manila range. Average and PostgreSQL `PERCENTILE_CONT` median values use `released_at - submitted_at` in hours.
- RPT-4: rejection count uses requests currently marked `REJECTED` from the inclusive `submitted_at` cohort. The rate is rejected count divided by submitted count, rounded to four decimal places, and is `null` for an empty cohort.
- RPT-5: a fixed 11-request PostgreSQL dataset matches hand-computed queue, volume, turnaround, and rejection values.
- Date filters are required, reject reversed ranges, and have no arbitrary range cap. Unknown query parameters and invalid grouping values return the standard HTTP 400 validation envelope.
- Report responses are non-paginated and grouped rows are sparse.
- Only active records personnel and administrators can access reports. Students receive HTTP 403, inactive records personnel receive HTTP 403, and anonymous callers receive HTTP 401.
- CSV export was not added because RPT-6 is a Should requirement outside S9.

## API coverage

- `GET /api/v1/reports/queue/`
- `GET /api/v1/reports/volume/?from=&to=&group_by=`
- `GET /api/v1/reports/turnaround/?from=&to=`
- `GET /api/v1/reports/rejections/?from=&to=`

OpenAPI documents all four paths, required date and grouping parameters, stable response structures, all six queue status keys, examples, and standard 400, 401, and 403 responses.

## Fixed dataset

The deterministic report dataset contains 11 requests:

- Current queue: one request in each pending status, five released, and two rejected; total 11 and pending total 4.
- November submissions: eight requests, split four each across two document types.
- November releases: document type A turnaround values 12, 24, and 84 hours, producing average 40 and median 24; document type B values 36 and 60 hours, producing average and median 48.
- November rejections: two of eight submitted requests, producing a rate of 0.25.
- Empty cohorts return no grouped rows and a null rejection rate.
- Additional regression cases verify UTC-to-Manila midnight boundaries, the inclusive final microsecond of a day, Monday week starts, and exclusion of non-released rows that happen to contain a release timestamp.

## Migration

`docrequests.0004_documentrequest_docreq_submitted_type_idx_and_more` applied successfully to development PostgreSQL. It adds `(submitted_at, document_type)` and a partial `(released_at, document_type)` index for `RELEASED` requests.

## Automated results

- Focused reports and API schema suite: 12 tests passed.
- Full PostgreSQL suite: 117 tests passed.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py migrate --check`: no pending migrations.
- `python manage.py spectacular --validate`: no schema validation errors.
- `git diff --check`: no whitespace errors; Git emitted only existing Windows line-ending notices.
- Independent review found no high- or medium-severity defects; its low-severity test and schema observations were addressed before final verification.

## Live PostgreSQL API check

The development server was restarted on the S9 code because the prior `--noreload` S8 process retained its old URL configuration. A temporary records user, student, document type, and three requests then exercised all four report endpoints over HTTP.

- Queue total/pending: 3/1
- November volume: 3
- November released count: 1
- Turnaround average and median: 24 hours
- November submitted/rejected: 3/1
- Rejection rate: 0.3333
- Student queue access: HTTP 403
- Anonymous queue access: HTTP 401

The temporary requests, users, JWT records, and document type were removed after verification. No temporary report data remains.
