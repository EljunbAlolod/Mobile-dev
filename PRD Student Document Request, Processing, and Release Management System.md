# PRD: Student Document Request, Processing, and Release Management System

Version 1.0 - Capstone Project 5 - Requirements baseline from `capstone-projects-finals.pdf`

## 1. Document basis

This PRD restates only the requirements for Project 5 and the common requirements in `capstone-projects-finals.pdf`, pages 1 and 6-9. Details that are not stated in that source are implementation choices, not capstone requirements.

## 2. Purpose and minimum implementation standard

The project must provide:

- A functional Django-based administrative web application.
- REST APIs using Django REST Framework (DRF).
- A PostgreSQL database.
- An installable Flutter Android application.
- A Flutter application that consumes actual DRF endpoints and displays persisted records.

Static screens, hardcoded-only data, and an unintegrated mobile prototype do not meet the minimum standard.

| System component | Required technology |
|---|---|
| Backend | Python and Django |
| APIs | Django REST Framework |
| Mobile | Flutter (Dart), targeting Android |
| Database | PostgreSQL |
| Web administration | Django templates, HTML, CSS, JavaScript, and Bootstrap or Tailwind |
| Authentication and security | Django authentication, DRF-compatible token authentication, and role permissions |
| API documentation and tests | OpenAPI or Swagger, and Postman or equivalent |
| Version control and distribution | Git repository, deployable server, and release APK |

## 3. Project description

The system supports electronic submission, processing, and release tracking for requests for academic documents, such as certificates of enrollment, certificates of grades, and transcripts of records.

Students use Flutter to submit and monitor requests. Records office personnel use the Django web interface to verify submitted requirements, process requests, and record release transactions.

The scope is request management, not the generation or modification of official academic records.

## 4. Project objectives

1. Digitize academic document requests and track their processing.
2. Provide DRF endpoints for request submission, validation, and status updates.
3. Develop a Flutter student interface for requests, attachments, and status tracking.
4. Implement controlled verification, processing, staff assignment, and release workflows.
5. Generate processing-time and document-request statistics.

## 5. Required system features

| Module | Minimum required functionality |
|---|---|
| Roles and profiles | Student, records personnel, and administrator |
| Document catalog | Available document types, requirements, and guidelines |
| Request submission | Document type, number of copies, purpose, and supporting attachments |
| Request identification | Unique request number and submission timestamp |
| Verification | Review completeness and accept or reject deficient requests |
| Processing workflow | Submitted -> Under Verification -> For Processing -> Ready for Release -> Released, with a rejection pathway |
| Staff assignment | Route requests to authorized personnel |
| Tracking | Status, history, timestamps, and staff action records |
| Notifications | In-app status-change and release-availability updates |
| Release recording | Release date, recipient, and delivery method |
| Dashboard and reports | Pending queues, volume, completion, and turnaround metrics |

## 6. Flutter mobile application

Students must be able to:

- Sign in.
- View document requirements.
- Submit requests and attachments.
- Track request status.
- See release instructions.

Authorized records personnel may review and update assigned requests through mobile views.

## 7. Project deliverables

- Django records office administration interface with PostgreSQL.
- DRF request, attachment, workflow, and reporting endpoints.
- Flutter Android student and staff application.
- Processing dashboard and reports.
- System diagrams, database design, and API documentation.
- Functional and security tests, APK, and deployment package.

## 8. Project completion evidence

- Authentication and role-based permission controls.
- Student profile and document catalog.
- Document request creation.
- File attachment validation and upload.
- Unique request-number assignment.
- Completeness verification.
- Authorized workflow transitions.
- Staff assignment and history log.
- Student tracking and notifications.
- Document release-transaction recording.
- Staff dashboard and processing reports.
- Flutter student and staff workflows.
- API validation, permission, and integration tests.
- Deployed system and live demonstration.

## 9. Common backend and API requirements

- Organize the Django project into appropriate applications.
- Implement PostgreSQL models, relationships, constraints, and repeatable migrations.
- Provide DRF endpoints for core CRUD operations and project workflows.
- Enforce server-side authentication and role or object permissions.
- Use serializer-based request validation and appropriate HTTP status codes.
- Provide pagination and search or filtering where applicable, with consistent API errors.
- Provide OpenAPI documentation with sample requests and responses.
- Test valid and invalid requests and permission enforcement.

## 10. Common Flutter requirements

- The Flutter Android app installs and runs on a physical device or emulator.
- Login, logout, and protected requests authenticate against the API.
- Screens and navigation are appropriate to the user's role.
- The application displays actual API data and creates or updates records through API requests.
- Input validation and meaningful loading, empty, offline, and error states are provided.
- Credentials are stored securely, and expired sessions are handled.
- Layouts are readable across common Android screen sizes.
- The release APK is tested against a deployed backend.

## 11. Documentation and quality assurance requirements

- Approved scope, problem statement, and measurable objectives.
- Software Requirements Specification (SRS).
- Use-case model with essential use-case descriptions.
- System architecture diagram, ERD, and data dictionary.
- Interface wireframes and API endpoint documentation.
- Backend, web, and Flutter source code under Git.
- Functional, integration, and authorization test results.
- Deployment and installation guide and user manual.
- End-to-end demonstration with representative sample records.

## 12. Final capstone submission package

| Deliverable | Minimum acceptance evidence |
|---|---|
| Capstone manuscript | Problem, objectives, scope, design, implementation, testing, and conclusions |
| Backend and web source | Django application, requirements or dependency file, and configuration example |
| API implementation | Working DRF endpoints and API documentation |
| Flutter source and APK | Complete mobile source and an installable Android release |
| Database | Models, migrations, and non-sensitive sample data |
| Design documents | Architecture, ERD, data dictionary, and use cases |
| Test records | Results for core functionality, integration, and access controls |
| Deployment | Accessible backend and reliable phone-to-server connection |
| Git repository | Complete project history, README, and setup instructions |
| Demonstration | Live complete transaction across Flutter, API, PostgreSQL, and Django administration |

## 13. Evaluation criteria

| Criterion | Weight | Required evidence |
|---|---:|---|
| Functional completeness | 25% | Required functional features and workflows operate correctly |
| Backend and API implementation | 20% | Data models, API quality, authentication, and authorization |
| Flutter mobile application | 20% | Mobile usability, real integration, and error handling |
| Database design and data integrity | 10% | Sound schema, constraints, consistency, and transaction handling |
| Testing and software quality | 10% | Documented tests and resolved critical defects |
| Technical documentation | 10% | Specifications, diagrams, API references, and guidance |
| Deployment and demonstration | 5% | Working deployment and verified end-to-end transaction |

## 14. Mandatory acceptance demonstration

A student must initiate a transaction using Flutter, submit it through DRF, persist the result in PostgreSQL, process or verify it through the Django web interface, and observe the updated result in Flutter.

All critical functional and security checks must pass before final acceptance.
