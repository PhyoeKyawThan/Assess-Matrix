# Deployment and recovery

Use a UCSH staging host with current TLS certificates, a patched ClamAV 1.4 LTS daemon
with updated signatures, and a separate staging MySQL volume. The Compose
deployment builds the locked Django and Expo dependencies, runs Django through
Gunicorn, uses Redis for Celery and shared throttling, and serves the exported web
app through Nginx. Start one Celery beat process. [Production Compose configuration](../compose.production.yml)

Place the Compose variables in a private file and supply it with `--env-file`.
Set `UCSH_DOMAIN`, `BACKEND_ENV_FILE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`,
`DB_ROOT_PASSWORD`, `TLS_CERT_DIRECTORY`, `CLAMAV_SOCKET_DIR`,
`CLAMAV_SOCKET_GID`, and `FIREBASE_ADC_DIRECTORY`. The TLS directory contains
`fullchain.pem` and `privkey.pem`. Give the API container's supplementary
group access to `clamd.ctl`. Set `StreamMaxLength` to at least 10 MiB.

The private backend environment file supplies the same application database name,
user, and password as Compose. Set a random `DJANGO_SECRET_KEY`, explicit
`DJANGO_ALLOWED_HOSTS`, HTTPS `DJANGO_CSRF_TRUSTED_ORIGINS`, and
`COOKIE_SECURE=true`. Keep provider delivery disabled on staging until test
accounts and devices are provisioned. For live delivery, provide a verified
Resend sender and API key, the Firebase project ID, and a least-privilege
Application Default Credentials file mounted under `/run/firebase/` for the
worker. Set `GOOGLE_APPLICATION_CREDENTIALS` to its path below `/run/firebase/`.
Set `PASSWORD_RESET_URL` to the HTTPS `/reset-password` page
to enable account recovery through Resend. Build Android with
`FCM_ANDROID_CONFIG` and the HTTPS API origin.
Use the expected signing key for the distribution channel.

Set `ASSESSMENT_REMINDER_LEAD_MINUTES` to the desired reminder window. It
defaults to zero, which disables scheduled reminders. Celery checks once a
minute for open online and hybrid assessments. Each student can receive one
reminder per effective deadline while their submission is outstanding.
External delivery follows the student's preferences.

```sh
docker compose --env-file /secure/assess-matrix.env -f compose.production.yml config --quiet
docker compose --env-file /secure/assess-matrix.env -f compose.production.yml build
docker compose --env-file /secure/assess-matrix.env -f compose.production.yml up -d mysql redis
docker compose --env-file /secure/assess-matrix.env -f compose.production.yml run --rm api python manage.py migrate --noinput
docker compose --env-file /secure/assess-matrix.env -f compose.production.yml up -d
```

`GET /healthz` is the operational readiness probe. It returns 200 when
the database responds and 503 when unavailable. Monitor Redis and the
worker separately, including pending deliveries and oldest retry age. Monitor
ClamAV availability, signature age, media volume capacity, certificate expiry,
and database disk capacity. Check an authenticated download and confirm a direct
request to `/_protected_media/` returns 404.

For coordinated backup, schedule a maintenance window and stop Nginx, the API,
and the notification worker and scheduler. Capture a MySQL logical dump and the
media volume in the same window. Record the image identifiers, schema version,
timestamp, and backup checksums, then restart services and verify readiness.
Encrypt backups and apply the university retention and access policy.

Restore into a separately named Compose project with isolated MySQL and media
volumes. Import the dump and media together, verify checksums, confirm the expected
migrations, and exercise enrollment history, a locked evidence sheet, and a
permission-checked download with synthetic accounts. Time the drill and record
measured recovery point and recovery time. Keep the previous deployment images
for rollback. When schema changes preclude an image-only rollback, use the
coordinated pre-change backup and follow the university recovery approval process.

Production release requires university UAT, actual Android and web delivery and
accessibility checks, verified recovery, and approval of the institutional decisions
in the policy register. [Quality gates](quality.md)
