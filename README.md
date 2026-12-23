# Support Tracker

A complete support request tracking application built with Django 5.2, Django REST Framework, PostgreSQL and a responsive server-rendered interface with vanilla JavaScript. No separate frontend build, database container, Nginx or Traefik is required. Use Coolify's existing HTTP/HTTPS proxy.

## Features

- Login/logout and password changes using Django's authentication system.
- **Home:** only trackers assigned to the signed-in user's developer account; overall status counters with year/month filters, current fiscal year counters, a dedicated In Progress Tickets section (latest 10 assigned in-progress trackers, with a link to all), and recent personal trackers.
- **Dashboard:** team-wide total, Open, Closed and Rejected counts; daily, yearly, monthly, developer and department breakdowns.
- **Trackers:** latest 100 inserted records per page, server-side search and status/developer/department/personal filters, all sixteen fields, including a free-text External Status independent of reporting status, detail drawer, new/edit forms, and inline bulk updates with staged changes.
- **Bulk API:** atomic INSERT, UPDATE and UPSERT using the unique Tracker No. as the match key; per-row validation errors; up to 1,000 JSON objects per request.
- **Settings:** configurable fiscal-year start month (default April), developer account administration, token administration and a health endpoint.

## Access model

| Capability | Developer | Staff/admin |
|---|---:|---:|
| Home report | Own only | Own only |
| Dashboard (team-wide) | Yes | Yes |
| Tracker list/detail | All readable | All readable |
| Create tracker | Assigned to self | Any active developer |
| Update tracker | Assigned to self, no reassignment | Any tracker |
| Bulk insert/update/upsert | No | Yes |
| Change fiscal year | No | Yes |
| Manage users/tokens in Django admin | No | With appropriate Django admin permissions |

There is no public signup and no tracker-delete API. Superusers can manage all admin data; regular Django staff users need explicit admin permissions for user and token administration. The application treats staff as trusted managers for API operations. Developer is a registered account's exact username; Owner is free text. Deactivation retains existing assignments. Create one user account for each developer.

## Reporting definitions

All report filters and groupings use **Created Date** (not insertion timestamp or deployment date), and count each tracker's **current** status. The Open reporting category also includes In Progress, In UAT, Pending For Deployment, Under Discussion and On Hold; tracker filters still distinguish each exact status. Today's activity means records with Created Date equal to today in the configured application timezone; it is not an activity-event log. Current FY uses the start month from Settings and is independent of the overall filter, as is Today's activity on Dashboard. A month with no year selected matches that calendar month in all years. Weeks, historical status transitions, and zero-filled months with no data are not included.

The list's default order is actual insertion timestamp descending, then database ID descending (so recently imported historical records appear first). Tracker No. is immutable, unique and case-sensitive. Dates are ISO date-only values (YYYY-MM-DD).

## Local development (SQLite, no PostgreSQL required for testing)

```bash
python -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Visit http://127.0.0.1:8000/. Sign in with the superuser you created. Create developer accounts under **Administration → Users**, then create or import trackers. SQLite is permitted only when DEBUG is true and no PostgreSQL connection is configured; production requires PostgreSQL. No default passwords or demo data are included.

Run the tests:

```bash
python manage.py test
python manage.py makemigrations --check --dry-run
```

## Deploy to Coolify

See [Coolify setup](docs/COOLIFY.md) for the full setup. Use the existing PostgreSQL server, ideally with a new empty, dedicated database and restricted application role. Push this project to your Git repository and use either normal Docker Compose deployment (`compose.yaml`; domain on the `support-tracker` service, internal port 8000) or Dockerfile deployment (port 8000).

Copy the variables in `.env.example` into Coolify's environment settings; supply your actual domain, database connection and secure secret. For production use HTTPS (Coolify's proxy); no host port publishing is included. The container starts with database migrations, static collection and optional one-time admin bootstrap; then serves with Gunicorn. Health checks at `/health/` verify database connectivity.

## API

All endpoints are under `/api/v1/`. Session-authenticated browser requests use Django CSRF protection; integrations use a Django REST Framework token from administration. Tokens are credentials; send only over HTTPS and rotate independently when necessary.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/trackers/ | Paginated list (100 by default); search/filter |
| POST | /api/v1/trackers/ | Create single tracker |
| GET | /api/v1/trackers/{id}/ | View a single tracker |
| PATCH | /api/v1/trackers/{id}/ | Partial update |
| POST | /api/v1/trackers/bulk/insert/ | New records only (staff) |
| POST | /api/v1/trackers/bulk/update/ | Existing records only (staff) |
| POST | /api/v1/trackers/bulk/upsert/ | Create missing, update existing (staff) |
| GET | /api/v1/reports/home/ | Personal counts and FY |
| GET | /api/v1/reports/dashboard/ | Team dashboard reports |
| GET | /api/v1/developers/ | Developer username/name lookup |
| GET | /health/ | Health/readiness |

See [API guide](docs/API.md), including example bulk payloads and error response. A JSON sample is in `docs/sample_bulk.json`.

## Project structure

```
config/          Django settings and URL configuration
tracker/         Models, initial migrations, API, reports, admin, tests
templates/       Login, Home, Dashboard, Trackers and Settings
static/          Responsive design and application interactions
docs/            Deployment and API documentation
Dockerfile       Python/Gunicorn image and healthcheck
compose.yaml     App service only (external PostgreSQL)
entrypoint.sh    Startup, migrations, bootstrap
.env.example     Environment variable template (no live secrets)
```

## Operational notes

Back up PostgreSQL regularly before migrations. Configure HTTPS and trusted proxy routing, login/API rate-limiting at your gateway, and monitoring appropriate to your organization. Rehearse deployment in a staging environment before importing business records. The current deliverable is a single-app deployment; if scaling replicas, run migrations as one controlled deployment step rather than starting multiple migration jobs concurrently.
