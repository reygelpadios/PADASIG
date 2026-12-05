import { defineRailway, github, postgres, project, service, volume } from "railway/iac";


const install = "pip install --no-cache-dir -r requirements-lock.txt";


export default defineRailway((ctx) => {
  const database = postgres("Postgres");
  const privateMedia = volume("padasig-private-media", {
    region: "iad",
    sizeMB: 1024,
  });
  // Keep the capstone staging deployment isolated from the existing main/
  // production source while retaining GitHub automatic deployments.
  const repository = github("reygelpadios/PADASIG", { branch: "railway-staging" });
  const databaseEnv = {
    DB_NAME: database.env.PGDATABASE,
    DB_USER: database.env.PGUSER,
    DB_PASSWORD: database.env.PGPASSWORD,
    DB_HOST: database.env.PGHOST,
    DB_PORT: database.env.PGPORT,
  };
  const safeStagingEnv = {
    ...databaseEnv,
    SECRET_KEY: ctx.shared.SECRET_KEY,
    ALLOWED_HOSTS: ctx.shared.ALLOWED_HOSTS,
    CSRF_TRUSTED_ORIGINS: ctx.shared.CSRF_TRUSTED_ORIGINS,
    PADASIG_PUBLIC_BASE_URL: ctx.shared.PADASIG_PUBLIC_BASE_URL,
    DEBUG: "False",
    TRUST_PROXY_SSL_HEADER: "True",
    TRUST_RAILWAY_PROXY_HEADERS: "True",
    SECURE_SSL_REDIRECT: "True",
    SECURE_HSTS_SECONDS: "300",
    SECURE_HSTS_INCLUDE_SUBDOMAINS: "False",
    SECURE_HSTS_PRELOAD: "False",
    DB_CONN_MAX_AGE: "60",
    SMS_ENABLED: "True",
    SMS_PROVIDER: ctx.shared.SMS_PROVIDER,
    TEXTBEE_API_KEY: ctx.shared.TEXTBEE_API_KEY,
    TEXTBEE_DEVICE_ID: ctx.shared.TEXTBEE_DEVICE_ID,
    TEXTBEE_BASE_URL: ctx.shared.TEXTBEE_BASE_URL,
    SMS_REQUEST_TIMEOUT_SECONDS: "10",
    GEMINI_ENABLED: "True",
    GEMINI_API_KEY: ctx.shared.GEMINI_API_KEY,
    GEMINI_MODEL: ctx.shared.GEMINI_MODEL,
    EMAIL_PROVIDER: "brevo",
    BREVO_API_KEY: ctx.shared.BREVO_API_KEY,
    BREVO_API_URL: "https://api.brevo.com/v3/smtp/email",
    BREVO_SENDER_EMAIL: ctx.shared.BREVO_SENDER_EMAIL,
    BREVO_SENDER_NAME: "PADASIG",
    BREVO_TIMEOUT_SECONDS: "10",
    BREVO_DAILY_SEND_LIMIT: "300",
    DEFAULT_FROM_EMAIL: ctx.shared.DEFAULT_FROM_EMAIL,
    ACCOUNT_ACTIVATION_TIMEOUT_SECONDS: "172800",
    INVITATION_MAX_ATTEMPTS: "5",
    INVITATION_RETRY_BASE_SECONDS: "60",
    INVITATION_RETRY_MAX_SECONDS: "3600",
    INVITATION_LOCK_TIMEOUT_SECONDS: "900",
  };

  // Match the existing Railway service name so the first IaC apply updates it
  // in place instead of deleting and recreating it.
  const web = service("PADASIG", {
    source: repository,
    // Static collection needs Django settings but never signs sessions or
    // tokens. Keep the real runtime SECRET_KEY out of the image build.
    build: `${install} && SECRET_KEY=build-only-collectstatic-key EMAIL_PROVIDER=disabled GEMINI_ENABLED=False SMS_ENABLED=False python manage.py collectstatic --noinput`,
    start: "gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 60 --access-logfile - --error-logfile -",
    preDeploy: "python manage.py migrate --noinput && python manage.py setup_osca_roles",
    healthcheck: "/health/",
    healthcheckTimeout: 120,
    replicas: { iad: 1 },
    volumeMounts: {
      "/app/private_media": privateMedia,
    },
    env: {
      ...safeStagingEnv,
      MEDIA_ROOT: "/app/private_media",
    },
  });

  // Workers are enabled for the approved staging demonstration. The staging
  // database starts empty, so no external notification is sent until a staff
  // member explicitly creates and confirms a fictional test record.
  const emailWorker = service("padasig-email-worker", {
    source: repository,
    build: install,
    start: "python manage.py process_invitation_queue --watch --poll-seconds 5",
    replicas: 1,
    env: safeStagingEnv,
  });
  const smsDispatchWorker = service("padasig-sms-dispatch-worker", {
    source: repository,
    build: install,
    start: "python manage.py process_sms_dispatches --watch --poll-seconds 5",
    replicas: 1,
    env: safeStagingEnv,
  });
  const smsSyncWorker = service("padasig-sms-sync-worker", {
    source: repository,
    build: install,
    start: "python manage.py sync_sms_dispatches --watch --poll-seconds 15",
    replicas: 1,
    env: safeStagingEnv,
  });

  return project("supportive-freedom", {
    resources: [
      database,
      privateMedia,
      web,
      emailWorker,
      smsDispatchWorker,
      smsSyncWorker,
    ],
  });
});
