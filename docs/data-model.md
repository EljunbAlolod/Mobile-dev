# ERD and data dictionary

```mermaid
erDiagram
    USER ||--o| STUDENT_PROFILE : has
    USER ||--o{ DOCUMENT_REQUEST : submits
    USER o|--o{ DOCUMENT_REQUEST : assigned_to
    USER o|--o{ REQUEST_EVENT : acts_on
    USER ||--o{ RELEASE_RECORD : records
    USER ||--o{ NOTIFICATION : receives
    DOCUMENT_TYPE ||--o{ DOCUMENT_REQUIREMENT : defines
    DOCUMENT_TYPE ||--o{ DOCUMENT_REQUEST : categorizes
    DOCUMENT_REQUIREMENT o|--o{ REQUEST_ATTACHMENT : maps_to
    DOCUMENT_REQUEST ||--o{ REQUEST_ATTACHMENT : includes
    DOCUMENT_REQUEST ||--o{ REQUEST_EVENT : records
    DOCUMENT_REQUEST ||--o| RELEASE_RECORD : has
    DOCUMENT_REQUEST o|--o{ NOTIFICATION : relates_to
    REQUEST_COUNTER {
      int year UK
      int last_number
    }
```

| Model | Principal fields |
|---|---|
| User | Django account fields and role: Student, Records, or Administrator |
| StudentProfile | User, unique student number, program, year level, optional contact number |
| DocumentType | Unique code, name, description, guidelines, copy limit, default release instructions, active flag |
| DocumentRequirement | Document type, label, description, upload requirement, display order |
| RequestCounter | Unique year and last allocated number |
| DocumentRequest | Unique request number, student, type, copies, purpose, status, assignee, workflow timestamps, release instructions |
| RequestAttachment | Request, optional requirement, private file path, original name, validated content type and size, upload time |
| RequestEvent | Request, event type, previous and next status, actor, note, timestamp |
| ReleaseRecord | Request, releasing user, release time, recipient name, delivery method |
| Notification | Recipient, optional request, status-change kind, title, body, creation and read times |

The request table constrains positive copies, valid workflow status, and release timestamps. Indexes support status queues, student history, assignments, volume, completion, and turnaround reports. Django session, permission, and JWT blacklist tables are framework-managed and omitted from the diagram.
