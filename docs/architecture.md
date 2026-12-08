# System architecture

```mermaid
flowchart LR
    A[Flutter Android] -->|HTTP or HTTPS; JWT; JSON or multipart| E[Network endpoint]
    B[Browser] -->|HTTP or HTTPS; session and CSRF| E
    E --> API[Django REST Framework]
    E --> WEB[Django templates and admin]
    API --> AUTH[Accounts and profiles]
    WEB --> AUTH
    API --> S[Document request services]
    WEB --> S
    API --> R[Reports]
    WEB --> R
    AUTH --> P[(PostgreSQL)]
    S --> P
    R --> P
    S --> F[(Private attachment files)]
```

Flutter stores JWT credentials in Android secure storage and communicates with `/api/v1/`. The browser console uses Django sessions and CSRF-protected forms. Both interfaces call the same transactional request services, so workflow and authorization behavior remain consistent.

1. **Submit:** DRF validates the student, catalog selection, request fields, and attachments. PostgreSQL stores the request, unique number, history event, and notification.
2. **Assign and process:** An administrator assigns Records personnel. The assignee verifies completeness, processes or rejects the request, records release instructions, and records release.
3. **Track:** Students read only their own requests and notifications. Records users open assigned details; administrators have oversight access. Attachments are streamed only after authorization.
4. **Report:** PostgreSQL queries provide pending queue, submission volume, completion, and turnaround metrics.

| Django app | Responsibility |
|---|---|
| `accounts` | Authentication, roles, and student profiles |
| `catalog` | Document types and requirements |
| `docrequests` | Submission, assignment, workflow, history, attachments, and release |
| `notifications` | Student status inbox and read state |
| `reports` | Queue, volume, completion, and turnaround queries |
| `api` | API routing, OpenAPI, and error envelopes |
| `webconsole` | Records and administrator browser workflows |
