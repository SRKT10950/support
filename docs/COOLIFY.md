# Coolify deployment (existing PostgreSQL)

## 1. Prepare PostgreSQL

Use the existing PostgreSQL **server**. Prefer a new empty database such as `support_tracker` to prevent the Django migrations from colliding with unrelated tables. If you already have a database specifically for this application, back it up and inspect existing tables before migrating.

As a PostgreSQL administrator, for a fresh database:

```sql
CREATE ROLE support_tracker_user LOGIN;
CREATE DATABASE support_tracker OWNER support_tracker_user;
```

Set the role password securely (e.g. using the PostgreSQL client command `\password support_tracker_user`), not a committed SQL password. The role needs access to the database and permission to create/alter its application tables in the chosen schema, but does not need server-wide superuser privilege.

If the database is a Coolify-managed resource on the same server, use its private connection address. If the Compose app and database are separate resources, configure them on a shared reachable Docker network; normal Coolify Compose deployments offer the predefined network option. Verify the hostname resolves from the app container. Never use localhost to refer to another container.

For external PostgreSQL, allow connections only from the application network or approved server address, and configure the appropriate TLS mode. If the server uses a private CA, provide its certificate and configure the matching PostgreSQL SSL options.

## 2. Add resource in Coolify

1. Extract the ZIP and push the contents of the `support-tracker/` directory to your Git repository. Keep the root-level Dockerfile and compose.yaml.
2. Create a Git-backed application in the appropriate Coolify project/environment.
3. Choose **Docker Compose** build pack with `compose.yaml` and normal deployment (not raw mode). Or choose **Dockerfile** and target internal port 8000. The compose service is named `support-tracker`.
4. For same-server standalone PostgreSQL, enable the predefined network connection in the Coolify Compose settings if necessary. Verify the app and database share a network and use the actual private database hostname.
5. Configure your domain for the app service, e.g. `https://tracker.example.com:8000` in a Coolify domain field that uses the port to identify the internal service. The public URL is **https://tracker.example.com**; Coolify routes to port 8000. Configure DNS and TLS in Coolify.
6. Do **not** add public PostgreSQL ports, app host port mappings, a second reverse proxy, or a duplicate PostgreSQL service. The app container exposes 8000 internally only.

## 3. Environment variables

Generate a secret locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set these in the resource's environment settings (replace every placeholder).

| Variable | Example / meaning |
|---|---|
| DEBUG | false (already set by Compose/Dockerfile) |
| SECRET_KEY | Generated secret; keep stable |
| ALLOWED_HOSTS | tracker.example.com,localhost,127.0.0.1 |
| CSRF_TRUSTED_ORIGINS | https://tracker.example.com |
| DATABASE_URL | postgresql://support_tracker_user:PASSWORD@DB_HOST:5432/support_tracker |
| TIME_ZONE | Asia/Kolkata |
| COOKIE_SECURE | true (HTTPS required) |
| SSL_REDIRECT | false (let the Coolify proxy enforce HTTPS; can enable after verifying forwarded scheme) |
| HSTS_SECONDS | 0 initially; enable when HTTPS is validated |
| ADMIN_USERNAME | Optional first admin username |
| ADMIN_PASSWORD | Optional first admin strong password (minimum 12 characters) |
| ADMIN_EMAIL | Optional first admin email |

If credentials contain reserved URL characters, percent-encode the username/password or use separate `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE` variables instead and leave DATABASE_URL empty. DATABASE_URL takes priority. All five required connection details must match your existing database.

For TLS, specify an appropriate `sslmode` query parameter in DATABASE_URL (e.g. `?sslmode=require` or `verify-full` with suitable trusted CA configuration). The database SSL setting is independent of web HTTPS.

## 4. Deploy and verify

Deploy. Startup applies migrations (up to 12 retries), collects static files and optionally bootstraps a first administrator. A pre-existing bootstrap username is never changed. If startup fails, check the application logs for connection or migration errors.

Open the resource terminal and run

```bash
python manage.py check
python manage.py showmigrations
```

If no admin was bootstrapped:

```bash
python manage.py createsuperuser
```

After the admin is created, remove ADMIN_PASSWORD and other bootstrap credentials from Coolify's configuration. Log in at the HTTPS domain and configure Settings → Fiscal year, then use Administration to create developer users and a staff API token. Verify:

- `GET https://tracker.example.com/health/` returns HTTP 200 and `{"status":"ok"}`.
- The login page assets load and staff can sign in.
- A developer sees only their own trackers on Home.
- Creating a tracker and bulk-upserting a test record on a staging database works.
- Database records survive a redeploy.

## Troubleshooting

- **Invalid HTTP_HOST**: add the public hostname (without protocol/port) and localhost to ALLOWED_HOSTS.
- **CSRF rejected**: include the public HTTPS origin in CSRF_TRUSTED_ORIGINS and verify the Coolify proxy forwards the original HTTPS scheme.
- **DB connection refused / host not resolved**: verify the private database hostname, port, shared network, DB firewall and credentials.
- **Migrations permission denied**: grant the app database role access to its own schema; do not grant server-wide superuser merely to fix a migration.
- **Unhealthy**: /health/ checks the app container's DB connection; check migration status and database access. Keep localhost in ALLOWED_HOSTS.
- **Login redirects or cookies fail**: ensure the application is served over HTTPS and proxy forwards X-Forwarded-Proto; keep the container private because it trusts this header.

## Coolify documentation

- https://coolify.io/docs/docs/applications/builds/docker-compose
- https://coolify.io/docs/core/networking/domains
- https://coolify.io/docs/databases/

The deployment is prepared for Coolify's regular proxy and your external PostgreSQL connection; the actual database credentials, private networking and domain settings must be supplied and verified in your installation.
