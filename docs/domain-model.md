# Logical ERD
```mermaid
erDiagram
 USER ||--o| STUDENT : identifies
 STUDENT ||--o{ PROGRAMME_ENROLLMENT : joins
 PROGRAMME ||--o{ CURRICULUM : versions
 CURRICULUM ||--o{ STAGE : defines
 STAGE ||--o{ STAGE_MODULE : requires
 MODULE ||--o{ STAGE_MODULE : maps
 PROGRAMME_ENROLLMENT ||--o{ SEMESTER_ENROLLMENT : history
 ACADEMIC_YEAR ||--o{ PERIOD : contains
 PERIOD ||--o{ SEMESTER_ENROLLMENT : hosts
 STAGE ||--o{ SEMESTER_ENROLLMENT : places
 SECTION ||--o{ SEMESTER_ENROLLMENT : groups
 SEMESTER_ENROLLMENT ||--o{ PROGRESSION_DECISION : records
 PERIOD ||--o{ OFFERING : hosts
 MODULE ||--o{ OFFERING : delivers
 OFFERING ||--o{ OFFERING_SECTION : groups
 SECTION ||--o{ OFFERING_SECTION : joins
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
 SECTION ||--o{ ANNOUNCEMENT : publishes
 USER ||--o{ NOTIFICATION : receives
 USER ||--o{ DEVICE : registers
 USER ||--o{ AI_REPORT : requests
```
All primary keys UUID. Unique period(year,term), term 1 or 2; unique stage(curriculum,year,term); unique semester enrollment(programme enrollment,period), module enrollment(offering,semester enrollment), mark(item,module enrollment), submission(item,module enrollment), version(submission,sequence). Section belongs to period and stage; offering sections must share period and compatible curriculum. One active plan per offering enforced transactionally; immutable published revisions. Result records store source revision, raw and weighted snapshot, calculation policy and timestamp. Announcements reference locked sheet versions; never silently replace. Protected files store opaque storage key, size, hash, MIME, scan status and owner association. Audit actor, action, target, timestamp, reason and correlation ID; no secrets. Outbox unique event/channel/recipient key. MySQL constraints plus service transactions for cross-row sums and concurrency. Physical column types/indexes and migration verification remain implementation design work.