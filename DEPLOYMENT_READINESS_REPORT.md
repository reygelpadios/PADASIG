# PADASIG Deployment Readiness Report

**Audit date:** 5 December 2026  
**Target:** Railway, Django 5.2 / PostgreSQL  
**Staging/demo decision:** **DEPLOYED AND OPERATIONAL for controlled fictional-data testing**
**Official production decision:** **NOT READY**

## Staging deployment result — 5 December 2026

- Public URL: `https://padasig-staging.up.railway.app`
- Railway project/environment: `supportive-freedom` / `staging`
- Source: GitHub branch `railway-staging`; a pushed health-check fix triggered automatic deployments successfully.
- Healthy services: `PADASIG`, `Postgres`, `padasig-email-worker`, `padasig-sms-dispatch-worker`, and `padasig-sms-sync-worker` (one replica each).
- Persistent storage: 5 GB PostgreSQL volume and 1 GB private-media volume mounted at `/app/private_media`.
- Effective runtime: `DEBUG=False`, HTTPS redirect enabled, Brevo configured through `EMAIL_PROVIDER=brevo`, TextBee enabled/configured, and Gemini enabled/configured with the rotated key and `gemini-3.1-flash-lite`.
- Runtime migrations completed successfully and the Administrator role was initialized. No seed command was run and no real notification was sent.
- Public checks passed for `/health/`, senior login, OSCA login, and representative WhiteNoise CSS assets over HTTPS.
- Focused mocked provider regression suite: **38/38 passed** (Brevo, Gemini, TextBee, and health checks). Migration drift check: no changes detected.
- Railway Hobby billing guardrails: $10 hard limit and $8 alert. Railway accepts whole-dollar alerts, so the requested $7.50 alert could not be represented exactly. Current and estimated bill were both $0.00 when checked; container and storage usage each showed less than $0.01.
- Backup blocker: Railway's current UI requires Pro to create manual backups or schedules. This applies to both PostgreSQL and private media. No plan upgrade was performed.

The staging deployment is suitable for the one-time capstone demonstration with fictional data and approved test recipients. It is not an official production release because the historical full-suite failures, shared-cache limitation, and verified backup/restore requirement remain unresolved.

## Executive assessment

PADASIG's core security and operational design is substantially developed, and the focused authentication, onboarding, account-management, bulk-registration, chatbot, and SMS test set passed. Local SMTP and TextBee are configured, and the project owner reports successful personal live-delivery tests. Those integrations were deliberately not called during this audit.

The immediate staging infrastructure blockers were remediated and deployed: Gunicorn and WhiteNoise are pinned, production security settings are environment-driven, Railway PostgreSQL references resolve correctly, private media uses a persistent volume, and the background workers run from the same isolated staging branch. `RAILWAY_STAGING_DEPLOYMENT.md` is the operational runbook.

Official production deployment should not proceed yet because the full regression suite is failing, shared cache/production observability remain incomplete, backup restoration is unverified, and a historical local Git object contains previously committed secrets. Railway connectivity, billing controls, the staging domain, runtime variables, and the approved first deployment are verified. Historical credentials must still be considered exposed unless each affected credential has been rotated; the staging Django secret and the Gemini and TextBee credentials used here were confirmed rotated.

The current five-digit Senior ID schema is internally consistent. The proposed Senior ID format change has not been implemented and must be treated as a separate, deliberate schema migration. Deployment may proceed later with the five-digit format only if that is an explicit product decision.

## Audit constraints and evidence

No production data was accessed or changed, and no seed command, real email, real SMS, or Gemini generation request was executed. The authorized staging deployment did run migrations against a new empty Railway database. Automated tests were run with:

```bash
GEMINI_ENABLED=False
SMS_ENABLED=False
EMAIL_PROVIDER=disabled
```

The audit reviewed source, migrations, settings, management commands, local configuration in redacted form, Git exclusions/history, and Railway's current official documentation.

### Commands and results

| Check | Result |
|---|---|
| `python manage.py check` | Passed |
| `python manage.py makemigrations --check --dry-run` | Passed: no model changes detected |
| `python manage.py migrate --check` | Passed: no unapplied local migrations |
| `python manage.py check --deploy` with staging values after remediation | Passed startup checks; only intentional HSTS subdomain/preload warnings remain |
| `python manage.py collectstatic --noinput` with `DEBUG=False` | Passed with WhiteNoise manifest storage |
| `gunicorn --check-config config.wsgi:application` | Passed |
| `python -m pip check` | Passed: no broken installed dependencies |
| Full Django suite after deployment changes | **Failed:** 231 tests; 1 failure and 41 errors |
| Focused critical suite after deployment changes | Passed: 103 tests |
| Brevo mocked integration and focused regression suite | Passed: 100 tests; no external requests |
| Brevo provider and invitation queue tests | Passed: 19 tests, including local daily limit and uncertain-outcome recovery |
| Railway CLI and environment inspection | Passed read-only preflight: CLI 5.77.1 authenticated; existing project/service linked; no database, volume, or domain; current deployment stopped/crashed on Trial |
| Railway IaC plan | Passed: no diagnostics or destructive changes; not applied |

The focused 103-test set covered the health endpoint, senior authentication, onboarding, profile behavior, chatbot security/session behavior, OSCA account administration, bulk registration/invitations, and TextBee unit behavior.

The full-suite failures are not safe to dismiss. Early errors show announcement fixtures that provide a payout date without the now-required start/end times. Later errors include a closed PostgreSQL test connection and one stale preview assertion expecting a previously rendered beneficiary summary. Repair the fixtures and connection lifecycle, then require all 231 tests to pass before official production deployment.

## Readiness matrix

| Component | Status | Evidence / remaining requirement |
|---|---|---|
| Senior authentication and lockout | Passed locally | Separate backend, hashed passwords, login throttling, idle timeout, POST logout, session revocation tests |
| Senior onboarding and activation | Passed locally | Password, profile, privacy gates and token activation are covered by focused tests |
| OSCA authentication and authorization | Passed locally | Active staff plus Administrator group required; forced staff password change; restricted custom admin site |
| Administrator protections | Passed locally | Last-administrator protection, self/superuser deletion restrictions, session revocation, audit preservation |
| Announcement workflow | **Failed regression gate** | Full announcement/wizard suite is not green |
| Beneficiary CSV validation | Passed focused checks | UTF-8, size, exact header, format, duplicate, registration, and spreadsheet-formula protections exist |
| Bulk senior registration | Passed focused tests | Transactional creation, duplicate checks, expiring validation payload, invitation queue |
| Duplicate prevention | Mostly passed | DB constraints, row locks, one dispatch per announcement/channel, case-insensitive benefit uniqueness; full suite still must pass |
| Gemini | **Staging ready** | Railway runtime is enabled/configured; rotated key and `gemini-3.1-flash-lite` passed a non-generating model metadata request; only sanitized intent-classification text is sent |
| TextBee | **Staging ready; controlled recipients only** | Railway runtime and both workers are healthy; explicit confirmation, outbox, uncertain-outcome protection, status sync, and safe retry remain in force; no deployment-time SMS was sent |
| Transactional email | **Staging ready; controlled recipients only** | Railway uses Brevo HTTPS with the invitation worker healthy; Gmail SMTP remains local; mocked provider/queue tests passed; no deployment-time email was sent |
| PostgreSQL migrations | Passed locally | No pending migrations; migration `announcements.0002` requires PostgreSQL/PLpgSQL as intended |
| Senior ID format | **Decision pending** | Schema, validators, CSV, snapshots, and constraints all enforce exactly five digits; no new-format migration exists |
| Static files | **Passed staging** | WhiteNoise collection completed and representative senior/admin CSS assets returned HTTP 200 over HTTPS |
| Uploaded/private media | **Mounted; persistence workflow unverified** | 1 GB Railway volume is mounted at `/app/private_media`; authenticated upload/redeploy verification still needs a fictional admin workflow; Hobby backups are unavailable |
| Production web server | **Passed staging** | Gunicorn runs one replica; migrations completed and `/health/` passes Railway's health probe |
| HTTPS/proxy security | Prepared for staging | Proxy header, HTTPS redirect, CSRF origins, secure cookies, and staged HSTS are environment-driven |
| Railway variables/services | **Passed staging** | Dedicated environment, public domain, PostgreSQL, private-media volume, and all three workers are healthy; GitHub automatic deployment was observed |
| Backups and recovery | **Blocked on Hobby** | Railway UI requires Pro to create manual or scheduled volume backups; no upgrade was performed and restore remains unverified |
| Accessibility | Partially verified | UI tests and accessible markup exist; no automated WCAG/axe result or production device matrix was found |

## Passed controls

### Authentication, permissions, and privacy

- Senior and staff authentication use separate backends.
- The senior session has a ten-minute idle timeout, browser-session expiry, `HttpOnly`, `SameSite=Lax`, and secure cookies when `DEBUG=False`.
- Login throttling keys conceal identifiers/IPs and use database locking.
- Senior onboarding enforces password replacement, profile completion, then privacy acknowledgment.
- Account activation uses Django's signed token generator and row locking.
- OSCA access requires an active staff account in the Administrator group or a superuser.
- Destructive account actions repeat authorization and eligibility checks under transaction locks.
- Permanent senior deletion removes current identity/contact data and anonymizes retained operational history.
- Private CSVs, PDFs, profile photos, posters, and reference images are served through authenticated views; there is no public `/media/` route.
- Uploads have size and signature/dimension checks. PDF checking is structural, not antivirus/content-disarm scanning; add malware scanning if the threat model requires it.

### Announcement, beneficiary, SMS, and invitation integrity

- Announcement publication, revision, archive, removal, inclusion sync, and SMS queuing use transactions and row locks.
- PostgreSQL triggers enforce staff ownership and main-announcement inclusion rules even for bulk writes.
- Beneficiary inclusion is announcement-specific and rebuilt atomically from a fully validated CSV.
- Benefit names are normalized and protected by a case-insensitive trimmed unique constraint.
- Live SMS requires explicit confirmation. Provider acceptance is recorded as submitted, not delivered.
- Network uncertainty is not blindly retried; batches with provider IDs are synchronized instead of resent.
- TextBee recipient numbers are normalized to `+639...`, and duplicate numbers are suppressed.
- Invitation delivery uses an explicit provider switch. Gmail SMTP remains available locally, Brevo uses HTTPS for Railway Hobby, and `disabled` makes no external call.
- The invitation queue retains `skip_locked`, bounded retry/backoff, stale-lock recovery, message-ID capture, and token-safe requeue behavior. Ambiguous Brevo transport outcomes are quarantined from automatic and bulk retry to prevent duplicate activation emails.
- The invitation requeue command rotates the unusable-password hash, invalidating previously exposed activation tokens without recreating the account.

### Gemini privacy boundary

Gemini is used only as a restricted intent classifier. PADASIG facts and senior-specific responses are generated locally. The outbound guard rejects email addresses, Philippine mobile numbers, long numeric identifiers, self-identifying phrases, Senior ID phrases, and prompt-injection patterns. Provider failures fall back to local behavior and are not shown to the user.

This design materially reduces disclosure risk, but the pattern filter is not a formal data-loss-prevention system. Keep Gemini optional, document the external processor in the privacy assessment, and monitor only metadata—not question text.

## Staging remediations and deferred production blockers

### 1. Production application server — prepared for staging

Gunicorn 27.0.1 is pinned and the exact one-worker staging start command is defined in `.railway/railway.ts` and `RAILWAY_STAGING_DEPLOYMENT.md`. Railway must not run Django's development server.

**Remaining verification:** run the configured health check and smoke tests on Railway after an approved deployment.

### 2. Static assets — prepared for staging

WhiteNoise middleware and `CompressedManifestStaticFilesStorage` are configured. The build command installs locked dependencies and runs `collectstatic`.

**Remaining verification:** confirm hashed CSS, JavaScript, logos, and theme assets load from the staging domain with `DEBUG=False`.

### 3. Private media — configuration prepared; Railway resource still required

`MEDIA_ROOT` is now environment-driven while retaining the existing local default. No `MEDIA_URL` was added, and private files remain behind authenticated Django views.

For initial staging, attach a Railway volume to the web service at `/app/private_media` and set `MEDIA_ROOT=/app/private_media`. Confirm a fictional upload survives redeployment. For future scale, choose one:

1. Preferred for scale: authenticated object storage with private objects and short-lived application-mediated access.
2. Minimum viable Railway setup: retain the documented volume. A volume prevents replicas and causes brief deploy downtime.

Do not put beneficiary CSVs or PDFs in a public bucket.

### 4. HTTPS and proxy settings — prepared for staging

The app now supports Railway's forwarded HTTPS header, secure redirects, explicit trusted origins, secure cookies, and environment-driven HSTS. `RAILWAY_PUBLIC_DOMAIN` is automatically added to allowed hosts and trusted origins.

Use these staging values:

```text
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
CSRF_TRUSTED_ORIGINS = ["https://<production-domain>"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

Start HSTS at 300 seconds after HTTPS is verified, then increase toward one year for official production. Keep subdomains/preload disabled until every subdomain is permanently HTTPS.

### 5. Full regression suite — deferred production blocker and staging risk

The failures do not prevent Gunicorn, static collection, migrations, health checks, or basic login from starting, and the focused 103-test safety-critical suite passed. However, they affect essential announcement/dashboard/wizard coverage. A staging demo may proceed only with fictional data and explicit acceptance of this risk. Official production remains blocked until the complete suite is green. Repair test factories to supply complete payout groups, fix the test-database connection lifecycle, and update the preview assertion to current intended behavior. Do not weaken model validation merely to satisfy stale tests.

### 6. Railway PostgreSQL variables — prepared for staging

The app now accepts explicit `DB_*` variables first and Railway's `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, and `PGPORT` as fallbacks. Connection health checks and an environment-driven persistent-connection age are configured.

The staging guide uses explicit `DB_*` Railway reference variables so the dependency is visible and reproducible.

### 7. Previously committed secrets

`.env`, `private_media/`, and `staticfiles/` are currently ignored, and no such sensitive files are tracked. However, the local Git object for commit `5170bd425cfa7858f1300b54a2ee34b84edf0a04` contains non-empty `SECRET_KEY`, TextBee, and Gemini values in `.env.example`. That commit is not in the currently displayed `main`/`origin/main` history, but its existence means the values must be treated as exposed if they were genuine or ever shared.

**Required fix:** rotate those credentials, keep only placeholders in examples, and remove the object from any branch, tag, backup, bundle, or remote history before sharing the repository. Never use GitHub secret-scanning bypass for real credentials.

## Important production risks

### Shared cache required for multiple web workers

Chatbot request de-duplication, pending-request state, and rate limits use Django's default cache. With no explicit `CACHES`, that is per-process local memory. Multiple Gunicorn workers can therefore have inconsistent Gemini/application rate limits and pending-request cancellation.

Before using more than one process/replica, configure a shared Redis cache. Until then, use one Gunicorn worker as a temporary correctness measure, accepting reduced capacity.

### Retention and sensitive operational data

Bulk-registration validated payloads contain personal data for up to two hours and require `purge_bulk_registration_drafts` to run regularly. SMS recipient snapshots contain names and mobile numbers, and provider/email error fields may retain third-party error text. Define retention periods, redact provider messages before persistence where necessary, restrict database access, and document deletion/backup retention.

### Health checks and observability

`/health/` now provides a no-cache, GET-only liveness response without touching the database or exposing secrets. Railway is configured to use it. Production still needs structured logging, error monitoring, worker liveness alerts, queue-age alerts, storage-capacity alerts, and notification failure alerts. Do not log activation URLs, tokens, recipient numbers, CSV rows, chatbot text, or credentials.

### Python runtime pinning

The repository now pins Python 3.13.16 in `.python-version`. Verify Railpack selects it and all locked wheels build on Railway.

### Senior ID format decision

Current models, database check constraints, CSV validation, SMS snapshots, templates, and tests assume exactly five ASCII digits. If the production data requires a different format, implement and test a separate data/schema migration before importing production data. Do not change only the regex or form validation.

## Railway services

Use one codebase with separate service start commands and shared PostgreSQL/secret variables:

| Service | Required | Start command | Notes |
|---|---:|---|---|
| `PADASIG` | Yes | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 60 --access-logfile - --error-logfile -` | Existing Railway service; update in place. Use one worker until Redis is configured |
| `Postgres` | Yes | Railway managed | Enable backups and alerts |
| `padasig-email-worker` | Yes when invitations are enabled | `python manage.py process_invitation_queue --watch --poll-seconds 5` | Same email-provider and DB variables as web; zero replicas until approved |
| `padasig-sms-dispatch-worker` | Yes when live SMS is enabled | `python manage.py process_sms_dispatches --watch --poll-seconds 5` | Makes TextBee send requests |
| `padasig-sms-sync-worker` | Yes when live SMS is enabled | `python manage.py sync_sms_dispatches --watch --poll-seconds 15` | Polls provider delivery state |
| Redis | Recommended before multi-worker scale | Managed Redis | Shared cache/rate limits/request state |
| Private media storage | Yes | Volume or private object store | Never public; back up separately |
| Maintenance scheduler | Recommended | See commands below | Purges expired PII drafts and old login counters |

Railway currently documents that outbound SMTP is available only on the **Pro plan and above**. Free, Trial, and Hobby must use a transactional email HTTPS API. Even on Pro, the SMTP provider may require Railway IP allowlisting; static outbound IPs are a Pro feature. See [Railway outbound networking](https://docs.railway.com/networking/outbound-networking).

## Required environment variables

Never paste real values into source files or commit history. Use sealed Railway variables for secrets where practical.

### Core web and security

```dotenv
SECRET_KEY=<new high-entropy production-only value>
DEBUG=False
ALLOWED_HOSTS=<production-domain>,<railway-domain>
PADASIG_PUBLIC_BASE_URL=https://<production-domain>
```

After the production settings fix, also define:

```dotenv
CSRF_TRUSTED_ORIGINS=https://<production-domain>,https://<railway-domain>
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=300
SECURE_HSTS_INCLUDE_SUBDOMAINS=False
SECURE_HSTS_PRELOAD=False
```

### PostgreSQL reference variables

Assuming the database service is named `Postgres`:

```dotenv
DB_NAME=${{Postgres.PGDATABASE}}
DB_USER=${{Postgres.PGUSER}}
DB_PASSWORD=${{Postgres.PGPASSWORD}}
DB_HOST=${{Postgres.PGHOST}}
DB_PORT=${{Postgres.PGPORT}}
```

Railway reference syntax and provided domains are documented in [Variables](https://docs.railway.com/variables) and [Variables reference](https://docs.railway.com/variables/reference).

### Transactional invitation email

```dotenv
EMAIL_PROVIDER=brevo
BREVO_API_KEY=<sealed secret>
BREVO_API_URL=https://api.brevo.com/v3/smtp/email
BREVO_SENDER_EMAIL=<verified sender>
BREVO_SENDER_NAME=PADASIG
BREVO_TIMEOUT_SECONDS=10
BREVO_DAILY_SEND_LIMIT=300
DEFAULT_FROM_EMAIL=PADASIG <verified sender>
ACCOUNT_ACTIVATION_TIMEOUT_SECONDS=172800
INVITATION_MAX_ATTEMPTS=5
INVITATION_RETRY_BASE_SECONDS=60
INVITATION_RETRY_MAX_SECONDS=3600
INVITATION_LOCK_TIMEOUT_SECONDS=900
```

For local Gmail SMTP instead:

```dotenv
EMAIL_PROVIDER=smtp
EMAIL_HOST=<provider SMTP host>
EMAIL_PORT=587
EMAIL_HOST_USER=<secret>
EMAIL_HOST_PASSWORD=<secret>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=PADASIG <verified-sender@example.gov.ph>
ACCOUNT_ACTIVATION_TIMEOUT_SECONDS=172800
INVITATION_MAX_ATTEMPTS=5
INVITATION_RETRY_BASE_SECONDS=60
INVITATION_RETRY_MAX_SECONDS=3600
INVITATION_LOCK_TIMEOUT_SECONDS=900
```

Use `EMAIL_PROVIDER=disabled` when no real delivery is authorized. Missing provider configuration defaults to disabled, invalid values stop startup, and PADASIG never falls back between providers after a failure. Railway Hobby should use Brevo HTTPS because Railway restricts outbound SMTP on that plan.

The Brevo implementation posts the existing rendered invitation body and activation URL to `POST /v3/smtp/email`, captures the returned message ID, honors explicit `429` retry delays, retries explicit temporary provider failures with the existing bounded backoff, and quarantines ambiguous transport outcomes from automatic and bulk retries. A mocked 100-test regression set covering authentication, onboarding, administration, invitation queues, Brevo responses, chatbot behavior, TextBee behavior, and health checks passed without making external requests. A real Brevo connection remains unverified until the owner performs the single-recipient procedure in `RAILWAY_STAGING_DEPLOYMENT.md`.

### TextBee

```dotenv
SMS_PROVIDER=textbee
SMS_ENABLED=True
TEXTBEE_API_KEY=<secret>
TEXTBEE_DEVICE_ID=<secret>
TEXTBEE_BASE_URL=https://api.textbee.dev/api/v1
SMS_REQUEST_TIMEOUT_SECONDS=10
```

Start with `SMS_ENABLED=False` in staging, verify the UI and outbox, then enable it only immediately before a controlled test with the dispatch worker supervised.

### Gemini

```dotenv
GEMINI_ENABLED=True
GEMINI_API_KEY=<secret>
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_TIMEOUT_SECONDS=10
GEMINI_ACCOUNT_REQUESTS_PER_HOUR=20
GEMINI_APPLICATION_REQUESTS_PER_HOUR=200
CHATBOT_ACCOUNT_REQUESTS_PER_HOUR=120
```

Confirm that the selected model is available to the production API project. Keep Gemini disabled until a shared production cache and privacy review are complete.

### Bulk registration and media

```dotenv
BULK_REGISTRATION_MAX_BYTES=2097152
BULK_REGISTRATION_MAX_ROWS=1000
BULK_REGISTRATION_DRAFT_TTL_SECONDS=7200
```

`MEDIA_ROOT` is not currently environment-driven. If using a Railway volume, mount it at the exact existing runtime path or first add a safe environment-driven storage setting.

## Build, migration, and start commands

These are the recommended commands **after** adding Gunicorn and a static-serving solution to the locked requirements.

### Build command

```bash
pip install --no-cache-dir -r requirements-lock.txt && python manage.py collectstatic --noinput
```

### Pre-deploy command

```bash
python manage.py migrate --noinput && python manage.py setup_osca_roles
```

Railway pre-deploy commands run after build, have service variables/private networking, and stop deployment on failure. They do not have mounted volumes, which is acceptable for these database-only commands. See [Railway pre-deploy commands](https://docs.railway.com/deployments/pre-deploy-command).

### Web start command

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 60 --access-logfile - --error-logfile -
```

Increase workers only after Redis-backed shared cache and load testing.

### Worker start commands

```bash
python manage.py process_invitation_queue --watch --poll-seconds 5
python manage.py process_sms_dispatches --watch --poll-seconds 5
python manage.py sync_sms_dispatches --watch --poll-seconds 15
```

### Scheduled maintenance

```bash
python manage.py purge_bulk_registration_drafts
python manage.py clear_expired_login_counters
```

Run both at least hourly. They do not send notifications.

## Recommended fix and deployment sequence

1. Rotate every credential found in historical Git content. Confirm GitHub secret scanning is clean.
2. Repair all full-suite failures and make the complete 231-test suite pass with external integrations disabled.
3. Decide whether production launches with five-digit Senior IDs. If not, design and test the separate migration before importing data.
4. Add Gunicorn, lock it, pin Python, and add an explicit Railway configuration/start command.
5. Add WhiteNoise or an external static service; verify hashed CSS/JS/images with `DEBUG=False`.
6. Add proxy-aware HTTPS, trusted-origin, redirect, and staged HSTS settings. Re-run `check --deploy` until clean.
7. Configure durable private media storage and verify authenticated upload/download after a redeploy.
8. Configure Railway PostgreSQL references and run migrations against an empty staging database.
9. Add Redis or retain one web worker temporarily. Verify session/chatbot/rate-limit behavior with the chosen topology.
10. Create staging services for web, email worker, SMS dispatch worker, and SMS sync worker. Keep SMS/Gemini disabled initially.
11. Run smoke tests for both login systems, onboarding, activation, permissions, CSV import, announcement lifecycle, private files, rollback-safe SMS confirmation, and accessibility at supported widths.
12. Verify Railway plan compatibility for SMTP. Perform one controlled owner-approved email, SMS, SMS-sync, and Gemini test; record provider IDs/statuses without PII.
13. Configure health checks, monitoring, alerts, database backups, media backups, and retention jobs.
14. Take and verify a pre-production backup, rehearse restore in staging, then schedule production cutover.

## Backup, recovery, and rollback

### Before every production migration

1. Pause OSCA writes and notification workers.
2. Create a Railway PostgreSQL backup/snapshot and an independent encrypted `pg_dump` where policy permits.
3. Back up private media separately; database backups do not replace media backups.
4. Record the Git commit, migration list, environment revision, and worker versions.
5. Restore the backup into an isolated environment and run integrity/smoke checks periodically; an untested backup is not a recovery plan.

Railway supports manual and scheduled volume backups, but restoring creates a staged replacement volume in the same project/environment. Wiping a volume deletes its backups. See [Railway backups](https://docs.railway.com/volumes/backups) and [Volumes](https://docs.railway.com/volumes/reference).

### Rollback decision

- If no migration ran, redeploy the previous known-good commit and worker image.
- If only backward-compatible additive migrations ran, roll back application code only after confirming old code tolerates the new schema.
- If a destructive or data-transforming migration ran, stop writes/workers and restore the verified database and matching media backup. Do not improvise a reverse migration in production.
- Keep SMS dispatch workers stopped during recovery to prevent queued duplicates. After restore, reconcile every queued/submitted/unknown TextBee batch by provider batch ID before resuming.
- Reconcile invitation queue status before restarting email workers so restored rows do not resend unexpectedly.

## Final go/no-go gate

Production is a **NO-GO** until all of the following are true:

- Full test suite passes with zero failures/errors.
- `python manage.py check --deploy` is clean under production settings.
- Gunicorn and static serving are installed, locked, and smoke-tested.
- HTTPS/proxy/CSRF settings are correct for the final domain.
- PostgreSQL variables resolve through Railway references.
- Private media survives redeploy and has a tested backup/restore path.
- Historical credentials are rotated and repository secret scanning is clean.
- Railway web and three worker services are configured and monitored.
- SMTP plan compatibility is confirmed.
- Senior ID launch format is explicitly approved.
- Staging restore, migration, permission, notification, and rollback rehearsals pass.

Until then, continue using the current environment for controlled development/testing only.
