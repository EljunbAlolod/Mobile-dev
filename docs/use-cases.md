# Use cases

| Use case | Actor | Main flow | Alternate outcome |
|---|---|---|---|
| Sign in | Student or Records personnel | Enter account credentials; the app stores tokens securely and opens role-appropriate navigation. | Invalid credentials are rejected; an expired session returns to sign-in. Administrators use the browser. |
| Browse catalog | Student | Select an available document type and read requirements and guidelines. | An empty catalog displays an empty state. |
| Submit request | Student | Enter copies and purpose, attach required files, submit, and retain the unique request number. | Invalid fields or files show validation feedback and save nothing. |
| Track request | Student | View status, timeline, notifications, release instructions, and release record. | Another student's request remains inaccessible. |
| Assign request | Administrator | Select an unassigned open request and assign active Records personnel. | Invalid users and already assigned or closed requests are rejected. |
| Verify and process | Assigned Records personnel | Start verification, confirm completeness, process, and mark ready with release instructions. | A deficient request follows the rejection path. |
| Record release | Assigned Records personnel | Enter recipient and delivery method; the system records release date and updates the student. | Invalid or duplicate release actions are rejected. |
| Review dashboard and reports | Records personnel or administrator | Review pending queues, volume, completion, and turnaround metrics. | Empty ranges return zero totals and no groups. |
| Maintain accounts and catalog | Administrator | Use Django admin to manage users, profiles, document types, and requirements. | Inactive catalog types are hidden from new submissions. |
