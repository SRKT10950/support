# Verification report — Support Tracker

## Automated backend checks

All 13 tests passed against SQLite and again against an isolated live PostgreSQL 16.2 server. PostgreSQL initial migrations were also applied successfully from a fresh empty database using DATABASE_URL. The suite exercises:

- Authenticated access and anonymous rejection.
- Django REST Framework token authentication and session CSRF.
- Developer write restrictions and staff-only bulk APIs.
- Bulk insert conflict, update missing-row rollback, partial update, and upsert idempotence.
- Batch validation, duplicate keys, required and immutable tracker number.
- Calendar year/month filtering, daily counts, department/developer/month/year breakdown totals.
- Personal Home scope and fiscal-year boundary dates.
- Recently inserted order, server-side search, 100-row pagination, detail retrieval.
- Page rendering, settings access and save, and health check.

Other checks: Django system check under local and production settings; model-to-migration consistency; compose YAML validation (one app service, internal port 8000); JSON example syntax; JavaScript syntax; static asset collection.

## Browser smoke test

A local Chromium browser smoke test using a temporary seeded development database passed: sign in, Home personal totals and FY, Dashboard counts and filter, server search, 100-record pagination, detail drawer, edit and create, FY settings, responsive/mobile rendering. No JavaScript errors were reported. Demo data and credentials are excluded from this package.

## Deployment scope

Dockerfile and Compose are provided but building/running the Docker image, live Coolify deployment, the user's existing database connection, real DNS/TLS, and production capacity/security testing were not performed. The deployment guide describes the required final environment-specific checks.
