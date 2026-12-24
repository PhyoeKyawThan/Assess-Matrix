# Sprint backlog
Each sprint is a proposed milestone, not a created GitHub milestone. Dates unassigned.
| Sprint | Stories | Acceptance gate |
|---|---|---|
| S01 | Requirements, ERD, contract, UX, policy register | Validated contract and reviewed design |
| S02 | DRF scaffold, Expo scaffold, MySQL, CI, auth, role shells | Both platforms build; role denial tests |
| S03 | Academic periods and direct modules mapped to compatible programs and semesters | CST semesters 1–2; CS/CT semesters 3–10 |
| S04 | Enrollment/import, progression, automatic module rosters and term lecturer assignments | All matching modules attach atomically; section and staff scope tests |
| S05 | Plan/category/item builder, scheduling | Allocation invariants and deadline tests |
| S06 | Online/hybrid submission, versions, private media | Ownership, upload limits and retry tests |
| S07 | Markbook, bulk marks, feedback, Decimal calculation | Independent fixtures and concurrency tests |
| S08 | Submit/return/verify/lock, announcement, Excel | Immutable snapshot and export reconciliation |
| S09 | Student history, progress, targets, class analytics | Released-only data and denominator tests |
| S10 | Inbox, FCM, Resend, AI insights | Outbox retries, privacy and grounding tests |
| S11 | Security, accessibility, Android/web UAT | University acceptance and release gates |
| S12 | Nginx, deployment, restore, operations handover | Staging smoke and recovery drill |
Map S01 to #2, S02 to #3, S03–04 to #4, S05–08 to #5, S09–10 to #6, S11–12 to #7. Split stories into individual issues before each sprint; each requires acceptance criteria, contract IDs, dependencies and test evidence. Formal GitHub milestone creation requires a supported write action or manual setup.

## Optional sections · 0.40.0

Follow [the seven phases](section-aware-teaching-plan.md). Staff place students and assign a lecturer to each term, module, program and optional section. Verify separate CS A, CS B and unsplit CT rosters, protected historical offerings, restricted lecturer access and exact combined result coverage with synthetic records. Hold co-teaching and incompatible official report formats for institutional review.
