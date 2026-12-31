# Assess-Matrix

Assessment-Based Student Performance Analysis System for UCSH.

The active clean-room v2 backend is [assess_matrix_backend/](assess_matrix_backend/README.md).
The responsive web and Android Expo client is [mobile/](mobile/README.md).
The original `backend/` directory, v1 API specification and legacy production
Compose remain reference only; never apply rebuild migrations to a legacy
or current academic database.

- [Rebuild plan](assess_matrix_backend/docs/backend-rebuild-plan.md)
- [Release handoff and test evidence](assess_matrix_backend/docs/backend-release-handoff.md)
- [v2 API contract](assess_matrix_backend/contracts/README.md)
- [Synthetic browser acceptance](mobile/README.md#repeatable-synthetic-chrome-acceptance)
- [Separate local and future deployment stack](assess_matrix_backend/README.md#isolated-compose-stack)

The safe rebuild scope is locally verified, not approved for live university
deployment. Unresolved institutional policies, production acceptance and
hosted verification are separate.
