# Logical ERD
```mermaid
erDiagram
 USER ||--o{ PROGRAMME_ENROLLMENT : joins
 PROGRAMME ||--o{ PROGRAMME_ENROLLMENT : records
 PROGRAMME_ENROLLMENT ||--o{ SEMESTER_ENROLLMENT : history
 ACADEMIC_YEAR ||--o{ PERIOD : contains
 PERIOD ||--o{ SEMESTER_ENROLLMENT : hosts
 PROGRAMME ||--o{ MODULE : classifies
 MODULE ||--o{ OFFERING : delivers
 PERIOD ||--o{ OFFERING : hosts
 OFFERING ||--o{ TEACHING_ASSIGNMENT : staffed
 USER ||--o{ TEACHING_ASSIGNMENT : teaches
 OFFERING ||--o{ MODULE_ENROLLMENT : roster
 SEMESTER_ENROLLMENT ||--o{ MODULE_ENROLLMENT : attends
 OFFERING ||--o{ PLAN : versions
 PLAN ||--o{ CATEGORY : allocates
 CATEGORY ||--o{ ITEM : contains
 ITEM ||--o{ SUBMISSION : receives
 MODULE_ENROLLMENT ||--o{ SUBMISSION : owns
 SUBMISSION ||--o{ SUBMISSION_VERSION : retains
 SUBMISSION_VERSION ||--o{ FILE : attaches
 ITEM ||--o{ MARK : assessed
 MODULE_ENROLLMENT ||--o{ MARK : earns
 OFFERING ||--o{ RESULT_SHEET : versions
 RESULT_SHEET ||--o{ RESULT_RECORD : snapshots
 MODULE_ENROLLMENT ||--o{ RESULT_RECORD : records
 RESULT_SHEET ||--o{ WORKFLOW_EVENT : audits
 USER ||--o{ NOTIFICATION : receives
 USER ||--o{ DEVICE : registers
 USER ||--o{ AI_REPORT : requests
```

All primary keys UUID. A semester placement has one program and semester in one academic period, with one placement per student per period and unique roll number per program/semester/period. Modules have a unique code and semester. Offerings are unique per module and academic period. Each placement is enrolled in every offering matching its semester, regardless of program. Module roster creation is backend-owned synchronization. Curriculum version, stage, mapping, and section entities have been removed. Historical results and audit records remain immutable. MySQL constraints and service transactions enforce these rules.
