# Optional sections and lecturer assignments

Proposed follow-up to [Academic setup from Excel](../academic-workbook.md).
The current OpenAPI 0.39.0 workflow shares a semester roster. This plan
describes the changes required before staff can import or assign sections.

## How it should work

Keep the module catalog unchanged. Store an optional section label on each
semester enrollment so a student can change sections between terms. Staff
can enter A, B or C directly without maintaining a section directory.

Each offering belongs to one academic period, module, program and section.
The module supplies the semester. A blank section means the program cohort
is unsplit. It never grants access to students in named sections.
One lecturer can hold many offerings. Each offering has one responsible
lecturer under this proposal.

For example, one Term 1 module in semester 3 could have these offerings.

| Program | Section | Lecturer | Visible students |
| --- | --- | --- | --- |
| CS | A | Lecturer 1 | CS A only |
| CS | B | Lecturer 2 | CS B only |
| CT | Blank | Lecturer 1 | Unsplit CT cohort only |

Different lecturers teaching the same section together require a separate
decision. Preserve both names for review and do not choose the first name
or create a combined login.

## Phase 1 — Agree on the contract

- Update the product baseline, architecture, sprint backlog and API guide.
  Specify how to normalize labels, handle blank sections, prevent mixed
  split and unsplit placements, and correct a section after enrollment.
- Document enrollment, assignment, offering, roster, history and reporting
  requests and responses in OpenAPI. Include permissions, filters, examples,
  validation errors and conflicts. Update Postman and generate TypeScript types.
- Confirm how staff handle co-teaching and how official reports combine
  sections with different assessment plans. Track unresolved cases separately.

Exit when the affected contracts and acceptance examples are approved.

## Phase 2 — Migrate enrollments and offerings

- Add an optional section character field to semester enrollment. Keep one
  placement per student per period and existing cohort roll uniqueness.
- Replace period/module uniqueness with period/module/program/section
  uniqueness. Use one canonical blank value so MySQL enforces uniqueness
  for unsplit groups too.
- Preserve historical offering IDs, rosters, assignments, submissions,
  marks and locked snapshots. Identify legacy offerings spanning programs
  before migration. Keep historical shared records intact and require
  explicit reconciliation before splitting active records with dependent work.

Exit when migration checks cover fresh and populated databases, duplicate
offerings, mixed legacy rosters and recovery without changing past results.

## Phase 3 — Enroll students and import Excel

- Add section to manual enrollment, bulk placement, term preparation,
  directory filters, history and both enrollment import formats. Staff
  choose the new term's section independently of the previous placement.
- Add optional `section` to both term enrollment tabs. Add `program_code`
  and optional `section` to both assignment tabs. Validate repeat module
  codes by program and section. Flag ambiguous older workbook rows in preview.
- Read A/B worksheet membership for 2CS and 3CS. Leave confirmed single
  rosters blank. Flag missing or conflicting section evidence for review.
  Split co-teacher names on Myanmar punctuation as well as English commas.
- Apply the same roster rules to placement, import, section correction and
  modules added during a term. Preserve semester-based module selection.

Exit when repeated imports are idempotent, invalid batches are atomic and
each student has one matching roster entry per applicable module.

## Phase 4 — Assign modules and display classes

- Let administrators select year, term, semester, program and optional
  section, then assign or change a lecturer for each offering. Show missing
  assignments and distinguish repeated module codes by cohort.
- Show the same labels in lecturer views, desktop tables and mobile cards.
  Update English and Myanmar text. Protect assignments with existing plans
  or results consistently across manual and Excel workflows.

Exit when the example above can be entered without overwriting another
offering and the lecturer with two offerings can distinguish both rosters.

## Phase 5 — Enforce lecturer access

- Scope server reads and writes by assigned offering across assessments,
  rosters, submissions, files, extensions, marks, feedback, notifications,
  analytics and result sheets. Apply scope before pagination and totals.
- Check direct record requests and every row in bulk writes. Reject the
  entire batch if a row belongs to another offering. Verify reassignment
  removes the previous lecturer's access.

Exit when synthetic permission tests cover different sections, programs
and terms, including identical section labels and unsplit cohorts.

## Phase 6 — Publish and export results

- Review and lock each offering independently. Combine the selected locked
  sheets by module for the official cohort report. Match each student to
  exactly one applicable snapshot per module and flag missing or duplicate
  coverage before publication.
- Show each module once in the summary and include section in student
  detail for Excel and PDF. Preserve the original allocation evidence,
  decimal totals and historical exports. Keep individual results private.

Exit when combined reports reconcile to locked records across split and
unsplit cohorts, including retries and overlapping publication attempts.

## Phase 7 — Verify locally and hand over

- Rebuild the eight-tab template and prepare a private local workbook from
  the timetable and roll calls. Reconcile lecturer identities, official
  login IDs and co-teaching exceptions before confirming an import.
- Run MySQL migration checks, backend workflow and DRF contract tests,
  lint, type checks, frontend tests and web export. Exercise the four roles
  on desktop web, mobile web and Android with synthetic fixtures.
- Record evidence, unresolved institutional decisions and recovery steps
  in the handover. Keep real rosters, filled workbooks and backups local.

Exit when the import, assignment, marking, review and export workflows have
been checked end to end and remaining limitations are documented.
