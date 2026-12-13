# S02 engineering foundation

The foundation is implemented on `feat/s02-foundation`. GitHub Actions and
reviewer approval are tracked on the pull request.

## Verified platform baseline

- Django 5.2.20 LTS, including the December 2026 security fixes.
- Django REST Framework 3.18.3 and SimpleJWT 5.5.1.
- MySQL 8.4.13.1 from the 8.4 LTS line, with `utf8mb4`. Compose and CI share
  the tested image digest.
- Expo SDK 58.1.3, React Native 0.88.2, React 19.3.0 and TypeScript 6.0.3.
- Expo SDK 58 requires Node 22.13 or newer. CI pins the December security
  release, [Node 26.15.0 LTS](https://nodejs.org/en/blog/release/v26.15.0).
- CI pins [Python 3.14.11](https://www.python.org/doc/versions/) for the
  Django 5.2 and DRF compatibility range.

The exact dependency resolutions are recorded in `uv.lock` and
`package-lock.json`. Expo package versions follow the SDK 58 compatibility matrix.

The development Compose service exposes MySQL on host port 3307 by default to
avoid colliding with a workstation MySQL service. Set backend `DB_PORT=3307`
when using it, or override `DB_EXPOSE_PORT`. Both `DB_PASSWORD` and
`DB_ROOT_PASSWORD` are required with no checked-in fallback. CI uses its
synthetic root account only to let Django create and destroy the isolated test
database; runtime configuration uses the least-privileged application user.

## Contract approval

OpenAPI 0.6.0 marks these S02 operations `approved-s02`:

- `postAuthLogin`, `postAuthRefresh`, `postAuthLogout`, `getAuthCsrf`
- `getMe`
- `getUsers`, `postUsers`, `getUsersById`, `patchUsersById`

Mobile clients receive rotating access/refresh JWTs and keep them in native
SecureStore. Browser clients initialize CSRF and receive only HttpOnly,
SameSite cookies; JWTs are never returned in browser JSON. Role changes
increment the user's token version and invalidate existing sessions. User
directory operations are administrator-only. New users have an unusable
password until the password-reset slice is approved and implemented.

The remaining OpenAPI operations stay `draft-specific`. Their generic errors,
examples, object scopes and state semantics are not implementation approval.

## Repository audit findings

- GitHub lists the twelve milestones from S01 through S12. Issue #3 is
  assigned to the S02 milestone.
- GitHub issue #2 remains open even though Phase 0 was merged in PR #1.
- The legacy mobile repository contains an EAS project ID, owner, Android
  package identity, Firebase filename and obsolete three-role naming. None were
  copied. Only its current Expo compatibility information informed version
  verification.
- The legacy backend uses a three-role model and obsolete assessment/final
  semantics. None of its domain model or behavior was copied.

## Verification

- MySQL 8.4.13.1 migrations and seven Django API tests passed. The tests cover
  four-role sign-in, current-user scope, administrator-only access, CSRF,
  token rotation, logout and role-change revocation.
- Ruff, mypy, Bandit and the migration drift check passed. OpenAPI validation
  and the 127-operation inventory check passed.
- On Node 26.15.0, a clean checkout installed from the lockfile. API type
  generation produced no diff, TypeScript and ESLint passed, and Vitest passed
  its navigation test. Expo exported 20 web routes and one Android Hermes
  bundle.
- The OSV audit found no Python advisories. npm audit passed the high severity
  threshold and reported three moderate findings in Expo tooling.
- The initial draft's Expo 58.0.26 lock built an x86_64 debug APK with
  Node 26.15.0, Java 21 and Android SDK 37. `apksigner verify` confirmed the
  signature for `mm.edu.ucsh.assessmatrix` targeting SDK 36. That build's SHA-256:
  `5c182524deba8d9325a02c233741f4dbe54e2f0920066329c8d2a34f5a0037ca`.
- CI repeats these checks and runs an Android APK build and CodeQL.

The initial hosted run exposed two setup issues. The Android job now installs
the SDK command-line tools explicitly. The mobile lock follows the updated
Expo SDK 58 dependency matrix reported by the hosted Expo Doctor check.

## Known limits

- The sign-in screen and Android icon use the supplied Assess-Matrix assets.
- FCM and Resend delivery are scheduled for S10.
- Expo Doctor passed 19 of 20 checks locally. The React Native Directory
  metadata request failed with an unexpected response. CI runs the full check.
- Browser and device acceptance testing remains part of the release gates.
- Production protected-media delivery through Nginx is scheduled for S12.
