# PADASIG Railway Staging Deployment Guide

This guide operates the deployed **fictional-data-only staging/demo environment**. The five-digit Senior ID format remains unchanged.

## Current deployment

- URL: `https://padasig-staging.up.railway.app`
- Project/environment: `supportive-freedom` / `staging`
- GitHub source branch: `railway-staging`
- Services: Django web, PostgreSQL, Brevo invitation worker, TextBee dispatch worker, and TextBee status-sync worker
- Volumes: 5 GB PostgreSQL and 1 GB private media at `/app/private_media`
- Billing controls: $10 hard limit and $8 alert (Railway does not accept the requested $7.50 decimal threshold)
- Automatic deployment: verified by pushing commit `91b278c` to `railway-staging`
- Backups: unavailable to create or schedule on Hobby in the current Railway UI; Pro is required. Do not upgrade solely for this demo without a separate cost decision.

## Safety defaults

- `DEBUG=False`
- `SMS_ENABLED=True` with dispatch still gated by explicit publication confirmation
- `GEMINI_ENABLED=True`
- `EMAIL_PROVIDER=brevo`
- Email, SMS dispatch, and SMS synchronization workers at one replica each
- One Gunicorn web worker until a shared Redis cache is configured
- No actual senior citizen records

The staging database starts empty. Workers remain idle until an authorized staff action creates a queued invitation or explicitly confirms a live SMS batch. Use only fictional recipients approved for the demonstration.

## Repository deployment configuration

Railway's current Infrastructure as Code file is `.railway/railway.ts`. It describes PostgreSQL, the web service, private media, and three workers. Review a plan before applying future changes:

```bash
railway login
railway link
railway config plan
```

Do **not** run another `railway config apply` until its plan has been reviewed. Runtime secrets are set directly on the staging services and must never be copied into this file or Git.

### Historical preflight and completed deployment — 5 December 2026

- Railway CLI `5.77.2` is installed and authenticated.
- The workspace uses the existing `supportive-freedom` project and a dedicated `staging` environment. No duplicate project was created.
- PostgreSQL, persistent private media, the public domain, and all workers are deployed and healthy.
- The workspace is on Hobby with the spending controls recorded above.
- The first IaC plan would have replaced the existing service because its name did not match. The configuration was corrected to update `PADASIG` in place and preserve its GitHub source.
- The final staging IaC plan completed with no diagnostics and no pending changes after apply.
- Migrations, static collection, HTTPS health checks, provider configuration, and GitHub automatic deployment were verified. No real email or SMS was sent during deployment.

The Railway TypeScript SDK is pinned as a development dependency in `package.json`; `node_modules/` is ignored.

## Stop or resume the demonstration environment

These commands affect only the dedicated `staging` environment. Scaling the four application services to zero stops compute charges from them while retaining PostgreSQL and both volumes:

```bash
railway service scale --service PADASIG --environment staging us-east=0
railway service scale --service padasig-email-worker --environment staging us-east=0
railway service scale --service padasig-sms-dispatch-worker --environment staging us-east=0
railway service scale --service padasig-sms-sync-worker --environment staging us-east=0
```

Before the demonstration, restore one replica for each service:

```bash
railway service scale --service PADASIG --environment staging us-east=1
railway service scale --service padasig-email-worker --environment staging us-east=1
railway service scale --service padasig-sms-dispatch-worker --environment staging us-east=1
railway service scale --service padasig-sms-sync-worker --environment staging us-east=1
```

Do not delete the PostgreSQL service or either volume merely to stop compute. Deletion can make demo data unrecoverable, and Hobby cannot create backups in the current Railway UI.

## 1. Reuse the linked project safely

1. Keep using the existing `supportive-freedom` project and `PADASIG` service. Do not create a duplicate project or rename the service before applying the current plan.
2. For stronger separation, create a dedicated `staging` Railway environment before deployment. The currently linked environment is named `production`, even though it has not hosted a working deployment.
3. Confirm or upgrade billing to Hobby and configure a project usage limit/alert.
4. Generate a Railway domain for `PADASIG`, then use that exact HTTPS URL in the shared host, CSRF, and activation URL variables.
5. Enter and seal the required shared variables listed below before applying the IaC plan.
6. Let the approved IaC apply create the `Postgres` service and volume. Do not import any local or production database.

## 2. Configure the web service

### Build command

```bash
pip install --no-cache-dir -r requirements-lock.txt && python manage.py collectstatic --noinput
```

### Pre-deploy command

```bash
python manage.py migrate --noinput && python manage.py setup_osca_roles
```

### Start command

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 60 --access-logfile - --error-logfile -
```

### Health check

```text
Path: /health/
Timeout: 120 seconds
```

Use the `On Failure` restart policy with at most five retries for staging.

## 3. Configure shared staging variables

Generate a new staging-only `SECRET_KEY`. Never reuse a local, historical, or future production key.

```dotenv
SECRET_KEY=<new sealed staging secret>
DEBUG=False
SMS_ENABLED=False
GEMINI_ENABLED=False
EMAIL_PROVIDER=disabled
ALLOWED_HOSTS=<generated-domain>.up.railway.app
CSRF_TRUSTED_ORIGINS=https://<generated-domain>.up.railway.app
PADASIG_PUBLIC_BASE_URL=https://<generated-domain>.up.railway.app
TRUST_PROXY_SSL_HEADER=True
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=300
SECURE_HSTS_INCLUDE_SUBDOMAINS=False
SECURE_HSTS_PRELOAD=False
DB_CONN_MAX_AGE=60
BULK_REGISTRATION_MAX_BYTES=2097152
BULK_REGISTRATION_MAX_ROWS=1000
BULK_REGISTRATION_DRAFT_TTL_SECONDS=7200
```

Railway automatically supplies `RAILWAY_PUBLIC_DOMAIN`; PADASIG also adds it to allowed hosts and trusted CSRF origins. Explicit values above make the intended domain clear and support a later custom domain.

### PostgreSQL references

The code accepts either `DB_*` or Railway's standard `PG*` variables. For explicit service references, add:

```dotenv
DB_NAME=${{Postgres.PGDATABASE}}
DB_USER=${{Postgres.PGUSER}}
DB_PASSWORD=${{Postgres.PGPASSWORD}}
DB_HOST=${{Postgres.PGHOST}}
DB_PORT=${{Postgres.PGPORT}}
```

Share the database references and the same `SECRET_KEY` with every worker. Seal secret variables after entry.

## 4. Configure persistent private media

1. Attach a Railway volume to **only** `PADASIG`.
2. Mount it at `/app/private_media`.
3. Set:

```dotenv
MEDIA_ROOT=/app/private_media
```

4. Keep one web replica. Railway volumes cannot be shared by multiple replicas.
5. Enable volume backups before uploading fictional demo files.

Do not define `MEDIA_URL` and do not use WhiteNoise for uploads. WhiteNoise serves only collected public static files. PADASIG continues to serve private uploads through authenticated Django views.

## 5. Worker services

Create three services from the same repository. Do not attach the media volume. Use the same database and shared application variables.

| Service | Start command | Initial state |
|---|---|---|
| `padasig-email-worker` | `python manage.py process_invitation_queue --watch --poll-seconds 5` | Zero replicas / not deployed |
| `padasig-sms-dispatch-worker` | `python manage.py process_sms_dispatches --watch --poll-seconds 5` | Zero replicas / not deployed |
| `padasig-sms-sync-worker` | `python manage.py sync_sms_dispatches --watch --poll-seconds 15` | Zero replicas / not deployed |

Workers need only the install build command:

```bash
pip install --no-cache-dir -r requirements-lock.txt
```

Do not assign the migration pre-deploy command to workers; the web service owns migrations.

### Email provider selection

`EMAIL_PROVIDER` is required for real delivery and is independent of `DEBUG`:

- `disabled` — safe default; no provider call.
- `smtp` — existing Django/Gmail SMTP path for local development.
- `brevo` — Brevo HTTPS Transactional Email API for Railway Hobby.

Invalid values stop Django at startup. Delivery never falls back from one provider to another.

### Railway Hobby: enabling Brevo HTTPS later

Register and verify the sender in Brevo first. Set these variables on both `PADASIG` and `padasig-email-worker`:

```dotenv
EMAIL_PROVIDER=brevo
BREVO_API_KEY=<sealed Railway secret>
BREVO_API_URL=https://api.brevo.com/v3/smtp/email
BREVO_SENDER_EMAIL=<verified sender address>
BREVO_SENDER_NAME=PADASIG
BREVO_TIMEOUT_SECONDS=10
BREVO_DAILY_SEND_LIMIT=300
DEFAULT_FROM_EMAIL=PADASIG <verified sender address>
ACCOUNT_ACTIVATION_TIMEOUT_SECONDS=172800
INVITATION_MAX_ATTEMPTS=5
INVITATION_RETRY_BASE_SECONDS=60
INVITATION_RETRY_MAX_SECONDS=3600
INVITATION_LOCK_TIMEOUT_SECONDS=900
```

Brevo's Free plan currently allows 300 email sends per day. PADASIG applies a conservative local daily ceiling before making another request. Brevo may also hold transactional messages after the provider limit is reached, so monitor Brevo transactional logs and keep the configured ceiling at or below the active plan limit.

On HTTP `201`, PADASIG stores Brevo's message ID and records the invitation as submitted/sent by the existing queue. Explicit `429`, timeout responses from Brevo, and server errors use the existing bounded retry schedule. A client transport timeout or disconnected response is treated as **uncertain** and is not automatically or bulk-retried, because Brevo may already have accepted it. Check Brevo's transactional logs before any deliberate manual recovery.

After variables are reviewed, scale only `padasig-email-worker` from zero to one for an approved fictional-recipient test.

### Local Gmail SMTP

Use this only in the local `.env`:

Railway currently allows outbound SMTP only on Pro and above. Free, Trial, and Hobby must use a transactional email HTTPS API. If the plan supports SMTP, set these variables on web and email worker before scaling the worker to one:

```dotenv
EMAIL_PROVIDER=smtp
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=<sealed secret>
EMAIL_HOST_PASSWORD=<sealed secret>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=PADASIG <verified sender>
ACCOUNT_ACTIVATION_TIMEOUT_SECONDS=172800
INVITATION_MAX_ATTEMPTS=5
INVITATION_RETRY_BASE_SECONDS=60
INVITATION_RETRY_MAX_SECONDS=3600
INVITATION_LOCK_TIMEOUT_SECONDS=900
```

Verify the sender and staging activation domain first. Then scale only `padasig-email-worker` to one for the approved fictional test.

### Enabling TextBee later

Keep both SMS workers at zero until approved. Then add sealed credentials to web and both SMS workers:

```dotenv
SMS_PROVIDER=textbee
SMS_ENABLED=True
TEXTBEE_API_KEY=<sealed secret>
TEXTBEE_DEVICE_ID=<sealed secret>
TEXTBEE_BASE_URL=https://api.textbee.dev/api/v1
SMS_REQUEST_TIMEOUT_SECONDS=10
```

Scale the synchronization worker and dispatch worker to one only when a controlled fictional-recipient test is ready. Turning on `SMS_ENABLED` changes newly confirmed batches to live mode, so review the queue before starting the dispatch worker.

## 6. Pre-deployment verification

Run locally with external delivery disabled:

```bash
GEMINI_ENABLED=False SMS_ENABLED=False EMAIL_PROVIDER=disabled python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py collectstatic --noinput
```

Run the focused safety-critical tests and review the known full-suite failures documented in `DEPLOYMENT_READINESS_REPORT.md`.

## 7. First staging deployment sequence

1. Rotate any credential that appeared in historical Git content.
2. Commit and push the reviewed deployment files.
3. Confirm Hobby billing and a usage limit, and decide whether to create a dedicated `staging` environment instead of using the environment currently named `production`.
4. Generate the `PADASIG` public domain and enter/seal the shared variables; leave email, SMS, and Gemini disabled.
5. Run `railway config plan --file .railway/railway.ts --environment <approved-environment>` again and verify there are no deletions or replacements.
6. Apply the reviewed plan only after explicit approval. This creates PostgreSQL, the private-media volume, and zero-replica workers and updates the existing web service.
7. Enable database and volume backups and verify the build, migration, startup, and health-check logs.
8. Confirm `/health/`, static assets, secure redirects, and the generated activation base URL.
9. Create only fictional Administrator and senior records through normal workflows.
10. Test login, onboarding, permissions, uploads, and announcement reading.
11. Enable Gemini or TextBee one at a time only after separate approval. Keep Brevo and the email worker disabled until its API key and sender are ready.

## 8. Estimated Railway staging cost

Railway Hobby has a **$5 monthly minimum that includes $5 of usage**. Current published usage rates include approximately **$10/GB-month RAM**, **$20/vCPU-month CPU**, **$0.05/GB egress**, and **$0.15/GB-month volume storage**. Builds are not billed as runtime compute.

For a lightly used fictional-data staging environment with one web replica, PostgreSQL, a 1 GB volume, minimal egress, and all three workers at zero replicas, a reasonable planning range is about **$5.55–$11.75 per month**. This is an estimate, not a quote; actual billing depends on measured RAM/CPU/storage usage. Review Railway's usage dashboard after the first week and set a hard usage limit or notification threshold.

Continuously running Python workers add RAM and CPU usage. For controlled TextBee or Gemini testing, scale only the required worker to one, observe the test, then return it to zero. Brevo remains disabled until separately configured and approved.

## 9. Personal Brevo delivery test

This procedure sends one real email only when you explicitly start the worker:

1. In Brevo, verify the exact sender address used by `BREVO_SENDER_EMAIL`.
2. Create a Brevo API key with the minimum transactional-email permission available. Store it only in local `.env` or a sealed Railway variable.
3. Set `EMAIL_PROVIDER=brevo`, the Brevo variables above, and the correct HTTPS `PADASIG_PUBLIC_BASE_URL`.
4. Keep `SMS_ENABLED=False`. Do not change the working TextBee or Gemini credentials.
5. Restart the web and email-worker processes so both read the same provider settings.
6. Through the normal OSCA workflow, create one fictional senior invitation addressed to an inbox you control.
7. Before starting the worker, confirm exactly one invitation is pending:

   ```bash
   python manage.py shell -c "from accounts.models import SeniorInvitation; print(SeniorInvitation.objects.filter(status='pending').count())"
   ```

8. Process only one row in the foreground:

   ```bash
   python manage.py process_invitation_queue --limit 1
   ```

9. Verify the Brevo transactional log first, then the inbox and activation link domain. Do not treat API acceptance alone as inbox delivery.
10. Switch back to `EMAIL_PROVIDER=disabled` and restart the worker after the test. On Railway, scale the email worker back to zero.
11. If PADASIG reports an uncertain outcome, do not press bulk retry. Reconcile the recipient and timestamp in Brevo's transactional log first. Only if Brevo confirms it was not accepted, explicitly rotate the activation token and requeue it:

   ```bash
   python manage.py requeue_senior_invitation <invitation-uuid> --confirm-not-accepted
   ```

## 10. Staging smoke checks

- HTTP redirects to HTTPS.
- `/health/` returns `{"status":"ok"}` without private data.
- Senior and OSCA login separation still works.
- Unauthorized private-file requests are rejected.
- Static CSS, JavaScript, logos, and theme assets load with `DEBUG=False`.
- A fictional upload remains available after a web redeploy.
- Activation links use the staging HTTPS domain.
- Email/SMS queues do not process while workers are stopped.
- No actual senior data is present.

## 11. Rollback

Before later schema changes, back up PostgreSQL and the media volume. For this initial empty staging deployment, a failed web release can be rolled back to the prior Railway deployment. Keep workers stopped during rollback. If migrations containing data transformations are introduced later, restore the verified database/media backup instead of assuming a code rollback is sufficient.
