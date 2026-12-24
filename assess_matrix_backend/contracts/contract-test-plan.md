# API v2 contract verification plan

The contract is reviewed before implementation. `contract-cases.json` contains
one trace row for every operation and records its success status, allowed role,
open policy gates, and required scenarios.

## Required scenarios

- Validate each success response against the OpenAPI response schema and each
  request example against its request schema.
- For protected operations, test unauthenticated (401), wrong role (403), and
  out-of-scope object (404) responses. Apply object scope before pagination and
  before returning bulk-row details.
- Test malformed field, type, date, decimal, state and file inputs (400), stale
  revision and invalid lifecycle transitions (409), oversized/unsupported files
  (413/415), throttling (429), and unavailable required dependencies (503).
- Retry operations with the same `Idempotency-Key`; the same request returns the
  original receipt/result, while reuse with a different request returns 409.
- For every `If-Match` operation, verify the matching revision succeeds and a
  stale revision returns 409 without partial writes.
- Verify import previews do not write academic rows. Confirm must revalidate
  actor, scope, digest and base revision and commit all changes or none.
- Verify StudentAssessment writes require membership in the assessment item's
  offering; zero remains a graded value and non-numeric states carry no mark.
- Verify result snapshots are immutable and publication only references locked
  snapshots. A schedule/reminder must never publish results.
- Verify students can read only their own placements, submissions, released
  marks, progress and published results. Lecturer reads/writes stay within
  assigned offerings. Student Affairs has no setup writes until U06 grants
  them.
- Verify no route, calculation or response introduces exam marks, GPA,
  automatic progression, automatic pass/fail, or AI official grading.

## Phase boundary

Phase 03 validates contract structure, operation IDs, references, synthetic
examples, generated artifacts and Postman parity. The current scaffold has no
academic DRF operations, so actual-response tests cannot pass yet. From Phase
04 onward, every implemented slice must run the applicable cases against real
DRF responses before that slice is considered complete.
