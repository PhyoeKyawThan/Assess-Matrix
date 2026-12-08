# Phase 0 readiness audit
Decision: conditional foundation readiness, not full contract approval or production readiness.
Evidence: product, architecture, logical ERD, authorization, workflows, design-system (UCSH sky blue), sprint backlog, traceability, OpenAPI 0.5.0 and 127-request Postman inventory. Inventory parity was checked; no runtime API exists.
## Blocking Phase 0 checks
- Run independent OpenAPI 3.1 validation and inventory script in CI; review actual results.
- Resolve contract defects: ItemInput lacks submission policy, lifecycle and instructions; MarkInput does not enforce status/raw mark relationship; PATCH must not reassign mark identity; auth transport alternatives need explicit negative tests; scoped access must be enforced in queries and permissions. Add operation examples and response schemas before implementing affected slices.
- Review PR and confirm foundation acceptance. Formal GitHub milestones unavailable through current integration; sprint table is interim.
## Foundation gate
Verify supported LTS/stable versions against upstream and lock dependencies; DRF/MySQL and Expo Android/web build; synthetic fixtures; CI; auth and role shell tests. Do not start feature slices until their contract is approved. No real data or credentials.
## Later policy gates
Rounding, missing/excused, late limits, shared offerings, report format, post-lock corrections, AI data permission and retention require university confirmation before affected features ship. Obtain complete approved crest; validate contrast and Burmese rendering. Hosting and recovery tests before production.
