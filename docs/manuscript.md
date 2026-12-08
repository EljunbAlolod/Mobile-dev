# Student Document Request, Processing, and Release Management System

## Abstract

This capstone implements an integrated system for submitting, processing, tracking, and recording the release of academic-document requests. The implementation combines a Flutter Android application, Django and Django REST Framework (DRF), PostgreSQL, and a Django browser console. Students can inspect configured document requirements, submit multipart requests with attachments, follow status history, receive notifications, and view release details. Records personnel can act on assigned requests, while administrators control assignment and system oversight. A transactional service layer applies the same workflow and authorization rules to mobile API and browser operations.

Repository evidence records 130 passing backend tests and 13 passing Flutter tests. Production-settings checks also passed. Final acceptance used a signed Flutter `0.1.0` release APK on a physical OPPO CPH2735 over a controlled USB-tether network. Transaction `DR-2026-000013` was submitted with a PDF attachment, assigned and completed through the browser workflow, returned to Flutter as released with five notifications, and appeared in the required reports. These results establish functional integration within the tested configuration. They do not establish institutional effectiveness, usability, policy compliance, or production readiness beyond that configuration because official Records Office inputs, reviewed literature, and formal user evaluation are not present in the repository.

## Chapter 1: Introduction

### 1.1 Project context

The active project baseline requires a Django administrative web application, DRF endpoints, PostgreSQL persistence, and an installable Flutter Android application that consumes actual endpoints rather than static or hardcoded data. The system concerns requests for academic documents and the operational steps around those requests. Its boundary is request management: it does not generate, edit, or certify official academic records.

The implemented application provides one persisted request lifecycle across mobile and browser interfaces. Flutter supports student submission and tracking and authorized Records functions. The browser console supports Records processing, administrator assignment, dashboards, and reports. Django administration supports account and catalog maintenance. The detailed requirements and traceability are recorded in the [Software Requirements Specification](srs.md).

### 1.2 Technical problem

The engineering problem is to maintain a consistent, authorized request state across several clients and components. A submission originates in Flutter, passes through a DRF multipart endpoint, stores relational data in PostgreSQL and files in private storage, is assigned and processed through the Django browser interface, and must then be visible in Flutter with its history, notifications, and release record. The system must prevent users from bypassing workflow order, reading another student's request, acting on an unassigned request, or downloading an attachment without authorization. It must also preserve request identifiers, event history, timestamps, and reportable data when several database records are changed by one business action.

This is a technical problem statement, not a claim about an institution's current process, transaction volume, delay, error rate, or service quality. No verified institutional baseline for those matters is contained in the repository.

### 1.3 Objectives

The project objectives are to:

1. Implement persisted submission and tracking of academic-document requests.
2. Expose authenticated DRF endpoints for catalog access, multipart submission, request retrieval, workflow actions, notifications, attachments, and reports.
3. Provide Flutter interfaces for student requests, attachments, status tracking, release information, and authorized Records actions.
4. Enforce role, assignment, validation, and ordered workflow controls on the server.
5. Record assignment, status events, release details, and notifications for traceability.
6. Produce pending-queue, request-volume, completion, and turnaround reports from PostgreSQL data.
7. Verify the integrated path from Flutter through DRF and PostgreSQL to the Django browser workflow and back to Flutter on a physical Android device.

### 1.4 Scope and limitations

The scope includes Student, Records, and Administrator roles; a configurable document catalog; request numbers; copies and purpose; validated supporting attachments; assignment; verification; rejection; processing; release instructions; release recording; status history; in-app notifications; dashboards; and reports. The [use cases](use-cases.md) define the actor-level flows, while the [data model](data-model.md) defines the persisted entities and relationships.

The system does not produce an official document or alter an academic record. It does not prove that the configured catalog entries are the official requirements of a particular Records Office. It does not include a repository-verified institutional process baseline, policy assessment, participant study, usability score, accessibility study, load test, or public Internet deployment. Final physical acceptance used one Android device and a private HTTP USB-tether network. Accordingly, the result is bounded to functional and security-control behavior exercised by the documented tests and acceptance transaction.

## Chapter 2: Related Technical Concepts and Research-Input Boundary

### 2.1 Related technical concepts

**Client-server integration.** Flutter acts as an Android client of versioned `/api/v1/` endpoints. DRF validates requests and serializes responses, Django browser views provide staff operations, and PostgreSQL is the shared system of record. This arrangement allows a change made through the browser to be retrieved by Flutter without duplicating state between interfaces.

**REST, JSON, and multipart transfer.** Authentication, catalog, request, workflow, notification, and reporting operations are exposed as HTTP endpoints. Ordinary representations use JSON, while request creation uses multipart fields so request data and supporting files can be validated together. The checked-in OpenAPI schema documents the contract.

**Role-based and object-level authorization.** Authentication establishes identity, but access also depends on role and object relationship. A student can submit and retrieve the student's own requests. Records personnel can access and update requests assigned to them. An administrator can assign open requests and has oversight access. These checks are enforced server-side rather than being left to mobile or browser navigation.

**Finite workflow and audit history.** The principal path is `Submitted -> Under Verification -> For Processing -> Ready for Release -> Released`, with rejection available during verification. Each action checks the expected current state. Events preserve the actor, timestamp, previous state, next state, and applicable note, while a separate release record stores the recipient, delivery method, releasing user, and release time.

**Transactional consistency.** Request creation and workflow operations affect related rows such as the request, counter, event, notification, attachment metadata, and release record. Database transactions and row locking protect these multi-record operations from partial updates and conflicting state changes. The service layer is therefore the business-rule boundary shared by API and browser controllers.

**Private-file handling.** Attachment metadata is relational, while file content is stored outside public media. Download is performed through an authorized application path. Upload validation checks file extension, detected PDF/JPEG/PNG content, size, document-type requirement mapping, and required uploads before the request is accepted.

**Operational reporting.** Reports are database-backed projections of request state. The queue report counts pending and per-status records. Volume groups submissions by day, week, or month and document type. Completion groups released requests by completion date and document type. Turnaround calculates hours from submission to release for released requests.

### 2.2 Research-input boundary

This chapter is a repository-based technical synthesis, not a literature review. No authors, publications, theories, comparative systems, citation claims, institutional statistics, policies, participant demographics, interview results, survey results, or user-study findings are introduced because they are not verified repository evidence. Formal related-literature content must be supplied from sources actually reviewed by the researchers and formatted under the institution's required citation standard.

Official Records Office catalog requirements and formal literature/user evaluation remain externally supplied. Catalog names, requirements, copy limits, release instructions, retention rules, approval rules, and other institution-specific operating policies must be confirmed by authorized Records Office sources before operational adoption. Demonstration data and successful software tests must not be presented as evidence that those external requirements have been approved.

## Chapter 3: Methodology and System Design

### 3.1 Engineering method and traceability

The repository follows a requirements-driven implementation and verification approach. The active product requirements are mapped into the [SRS](srs.md), and the design is decomposed into [architecture](architecture.md), [data model](data-model.md), and [use cases](use-cases.md). The generated OpenAPI contract, automated tests, deployment instructions, and [acceptance register](test-results/acceptance.md) provide implementation and verification evidence. This method evaluates whether the software satisfies the documented technical baseline; it is not a substitute for a formal research methodology involving human participants.

### 3.2 Flutter Android client

Flutter provides role-appropriate Android screens backed by actual API data. Student functions include sign-in, catalog and requirement viewing, request validation and multipart submission, request history, notifications, release instructions, attachments, and release-record display. Authorized Records users can view their assigned queue and perform workflow actions. The client accepts an explicit HTTP or HTTPS API base URL ending in `/api/v1/`, stores JWT credentials through Android secure storage, rotates or refreshes sessions, and returns to sign-in when refresh fails. Loading, empty, validation, offline, and error states are part of the documented mobile behavior.

### 3.3 Django, DRF, and PostgreSQL

Django separates responsibilities into accounts, catalog, document requests, notifications, reports, API infrastructure, and the browser console. DRF supplies authenticated, paginated, filterable endpoints with serializer validation and a consistent error envelope. PostgreSQL persists users and profiles, catalog data, yearly request counters, requests, attachment metadata, events, release records, and notifications. Database constraints and indexes support valid request data, status queues, student histories, assignments, and reports.

The browser console uses Django templates and sessions for Records and Administrator work. Django administration is used for account, profile, document-type, and requirement maintenance. Both browser and API controllers call the same document-request services rather than implementing separate workflow rules.

### 3.4 Service layer and workflow design

Request creation validates the active catalog item, copies, purpose, uploaded content, and requirement mapping inside a transaction. A locked yearly counter produces identifiers in the form `DR-YYYY-NNNNNN`. The same transaction creates the request, attachment records, initial event, and initial notification; stored files are cleaned up if creation fails.

Assignment and every workflow transition are transactional and lock the target request. Only an active administrator can assign an open, unassigned request to active Records personnel. The assignee or an administrator can execute an allowed transition. Starting verification, confirming completeness, marking ready, rejecting, and releasing each validate the current state. Ready-for-release requires instructions. Release requires a recipient and delivery method and creates a one-to-one release record. Successful status changes create history events and student notifications.

### 3.5 Roles and information flow

The Student role owns submissions and can read only its own requests, attachments, notifications, history, and release details. The Records role works from an assigned queue; a Records user cannot act on or download files from another assignee's request. The Administrator role controls assignment and oversight and uses the browser for administration. These responsibilities correspond to the actor flows in the [use-case specification](use-cases.md).

### 3.6 Security design

The API uses JWT bearer authentication. Configured access tokens last 30 minutes; refresh tokens last seven days, rotate on use, and are blacklisted after rotation. The browser console uses Django sessions and CSRF-protected forms. Active-account, role, ownership, assignment, and transition checks execute on the server. Password validation uses Django's similarity, minimum-length, common-password, and numeric-password validators.

Attachments have no public URL. Production configuration requires an absolute private storage path separate from static and public media, with file and directory modes of `0600` and `0700`. Authorized downloads are streamed only after object-level checks. Production settings also require `DEBUG` to be false, a nontrivial secret key, and exact allowed hosts. Release signing credentials are supplied outside the repository.

### 3.7 Controlled-network HTTP deployment

The deployment design supports HTTPS for hosted use or HTTP only on a controlled school or local network. The accepted configuration used Waitress, PostgreSQL, persistent private attachment storage, a restricted USB-tether address, and an APK built for that address. Browser requests remained session- and CSRF-protected, but HTTP does not encrypt traffic. The USB-tether result therefore demonstrates reachable integration in a controlled network; it does not justify exposing the same configuration to an untrusted or public network. HTTPS settings are available for redirect, secure cookies, HSTS, and proxy handling when TLS is configured.

### 3.8 Testing strategy

Backend testing covers valid and invalid authentication, expiry, roles, object permissions, catalog behavior, multipart validation, assignment, ordered transitions, atomicity, history, notifications, release records, reports, CSRF, and browser workflows. Flutter tests cover session rotation and expiry, network-failure logout, attachment validation and multipart construction, sign-in, responsive request validation, resource states, assigned queues, workflow actions, release, and rejection. Production checks validate settings, migrations, static assets, WSGI serving, Swagger, browser login, and physical network reachability. Final acceptance then exercises one complete transaction across Flutter, DRF, PostgreSQL, the browser console, and back to Flutter.

## Chapter 4: Implementation and Evaluation

### 4.1 Implemented result

The implementation connects the required layers through persisted data. Flutter submits to DRF; the service layer validates and commits the request; PostgreSQL retains the request domain; the Django browser console assigns and processes it; reporting queries aggregate it; and Flutter retrieves the resulting status, history, notifications, attachment, instructions, and release record. Component responsibilities and the request lifecycle are detailed in the [architecture document](architecture.md).

### 4.2 Automated and production checks

The backend verification record dated December 8, 2026 reports **130 passing tests** across accounts, API, catalog, document requests, notifications, reports, and the web console. `manage.py check` passed, `makemigrations --check --dry-run` found no changes, and the listed migrations applied successfully. Under production settings, the project check passed, static files were collected, and Waitress served Swagger and browser login with HTTP 200 on a local smoke-test port. A production-settings Waitress process bound to the restricted USB-tether address also returned HTTP 200 from the physical phone.

The Flutter verification record reports `flutter analyze --no-pub` with no issues and **13 passing Flutter tests**. One opt-in live API test was skipped because disposable server fixture credentials were not supplied. This skipped test remains a testing limitation even though the separate physical acceptance workflow passed.

### 4.3 Signed release artifact

The retained final APK has version **0.1.0** and was built for the controlled tether endpoint. Its recorded properties are:

| Property | Verified value |
|---|---|
| APK SHA-256 | `613D3657453906ECCCFD786DFA13E08B60EB291436694F7F609626713C00CC83` |
| Signature scheme | APK Signature Scheme v2 |
| Signer | One RSA-3072 signer |
| Signer certificate SHA-256 | `FDEB86009278EA217BE4C82B68AF961B4B0E58C41BB51FCC69A76FB4214DA5C9` |

The acceptance register records successful `apksigner verify` validation. These values identify the evaluated artifact; they do not by themselves attest to future builds or artifacts with a different digest.

### 4.4 Physical end-to-end acceptance

On December 6, 2026, the final signed release APK was installed on a physical **OPPO CPH2735** and connected to a Waitress backend at transient URL `http://10.33.47.59:8000` over private USB tethering. The release build submitted transaction **`DR-2026-000013`** with one PDF attachment. A demo administrator assigned the request through the browser console. The Records browser workflow then completed verification, completeness confirmation, ready-for-release, and release through HTTP sessions protected by CSRF controls.

PostgreSQL and the application services confirmed the request, one attachment, six events, five notifications, and the release record. After refresh, Flutter displayed the released status, all **five workflow notifications**, release instructions, recipient, delivery method, attachment, and timeline without recorded Flutter or Android runtime errors. The transaction appeared in the volume, completion, and turnaround reports. This completed the mandatory path from Flutter to DRF to PostgreSQL to Django web processing and back to Flutter. The exact acceptance record is available in the [acceptance register](test-results/acceptance.md).

### 4.5 Evaluation boundary

The evidence supports functional completeness of the tested workflow, persistence across components, enforcement covered by automated authorization tests, installability of the identified signed APK, and network integration on the stated phone and tether deployment. It does not provide comparative performance data, production workload behavior, long-term reliability, penetration-test findings, usability outcomes, user satisfaction, institutional impact, or approval of catalog and policy content. No such conclusions are inferred from test counts or one successful transaction.

## Chapter 5: Conclusions, Limitations, and Recommendations

### 5.1 Conclusions

The project achieved the repository-defined technical objective of an integrated document-request management system. The evidence demonstrates actual Flutter-to-DRF communication, PostgreSQL persistence, browser-based assignment and processing, controlled workflow transitions, private attachment access, notifications, release recording, and database-backed reports. The 130 backend tests, 13 Flutter tests, production checks, verified signed `0.1.0` APK, and completed physical transaction `DR-2026-000013` provide mutually supporting automated and end-to-end evidence.

The conclusion is deliberately limited: the system is functionally accepted for the documented controlled configuration. It cannot yet be described, from repository evidence alone, as institutionally validated, usable by a representative population, compliant with unstated Records Office policies, secure on a public network, or proven under production scale.

### 5.2 Limitations

- Official document types, requirements, copy limits, release instructions, and Records Office policies have not been supplied as verified institutional inputs.
- Formal literature review and citations are outside the repository evidence.
- No approved participant-based usability, accessibility, satisfaction, or operational-impact evaluation is recorded.
- Physical acceptance used one OPPO CPH2735, one signed APK, one final representative transaction, and a transient controlled USB-tether endpoint.
- HTTP protected access by network restriction, authentication, authorization, sessions, and CSRF, but did not provide transport encryption.
- One opt-in Flutter live API test remained skipped for lack of disposable fixture credentials.
- Load, endurance, concurrency at operational scale, backup restoration, disaster recovery, and independent security assessment are not documented as completed evaluations.

### 5.3 Recommendations

1. Obtain authorized Records Office catalog requirements and operating rules, configure them through the administrative interface, and record formal approval separately from demonstration data.
2. Add the formal literature review and any institutional baseline only from reviewed, citable, and authorized sources; do not infer them from software behavior.
3. Conduct an approved user evaluation with a defined protocol, participant basis, tasks, measures, and reporting method before making usability or service-improvement claims.
4. Use HTTPS with a trusted certificate for any network beyond the controlled demonstration environment, retain exact-host and private-storage restrictions, and protect server secrets and the permanent signing key through documented backup and access procedures.
5. Expand acceptance across additional supported Android devices and network conditions and add load, concurrency, backup-restore, and recovery tests appropriate to the intended deployment.
6. Supply disposable server fixtures in an isolated test environment so the skipped live Flutter API test can run repeatably without depending on retained operational data.
