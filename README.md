# Content Operations Admin Panel

A Dockerized internal admin platform for managing content production and multi-account
social distribution — clients, projects, creators, devices, proxies, accounts, content
review, distribution queues, and a publishing calendar.

Built with **Django 5** + **Django REST Framework**, backed by **PostgreSQL**, with
**Celery** + **Redis** for scheduled/background jobs, served behind **Gunicorn** and
**Nginx**, with static assets handled by **WhiteNoise**. Configuration follows the
[12-factor](https://12factor.net/config) methodology — everything is driven by
environment variables, with no secrets in the codebase.

---

## Tech Stack

| Layer            | Technology                                             |
| ---------------- | ------------------------------------------------------ |
| Web framework    | Django 5.1, Django REST Framework, django-filter       |
| Async / jobs     | Celery 5, django-celery-beat, Redis                    |
| Database         | PostgreSQL 16                                           |
| App server       | Gunicorn (3 workers)                                    |
| Reverse proxy    | Nginx (gzip, static/media serving, long-poll timeouts) |
| Static files     | WhiteNoise (compressed, manifest storage)              |
| Packaging        | `uv` + `pyproject.toml` (locked via `uv.lock`)         |
| Runtime          | Python 3.12, Docker + Docker Compose                   |

## Highlights

- **12-factor configuration** — `SECRET_KEY`, database, Redis/Celery, allowed hosts and
  CSRF origins all read from the environment via `django-environ`. Safe defaults for
  local dev; nothing sensitive is committed.
- **Custom Django admin** used as the primary UI:
  - Soft-delete / archive pattern via a `TimestampedModel` base and an `ActiveManager`
    that hides archived rows by default, with an `ArchivableAdmin` exposing archive /
    restore bulk actions.
  - Domain validation baked into the models — cloud-storage link allowlisting
    (Google Drive, Dropbox, OneDrive, Yandex.Disk, Mega, iCloud, Box, pCloud, …),
    Telegram/email/phone contact normalization, and cross-entity integrity checks
    (a creator must belong to a project before creating content for it).
  - Productivity affordances — autocomplete fields, `select_related` list tuning,
    inline editors, custom "save and add another in this theme/project" flows, and
    bulk multi-URL content ingestion from a single form.
  - Hardened `User` admin: deletion disabled in favor of reversible archive/restore.
- **Signals** auto-name content units and auto-provision a system "Used Content" theme
  per project.
- **REST API foundation** — DRF configured with session auth, `IsAuthenticated` default
  permissions, and filter/search/ordering backends ready to expose model endpoints.
- **Health endpoint** at `/health/` for container/orchestrator probes.

## Data Model (overview)

`Client` → `Project` → (`Creator`, `Theme`, `Content`) with `CreatorProject` /
`ProjectTheme` join tables; infrastructure entities `Proxy`, `Device`, `Account`; and
operational flows `Distribution` (content → device/account queue) and `ContentCalendar`
(scheduled publications). See `app/core/models.py`.

## Running Locally

Requirements: Docker and Docker Compose.

```bash
# 1. Configure environment
cp .env.example .env
# edit .env — set a real SECRET_KEY and DB_PASSWORD

# 2. Build and start the stack (db, redis, web, nginx, celery, celerybeat)
docker compose up --build -d

# 3. Create an admin user
docker compose exec web python manage.py createsuperuser
```

Migrations and `collectstatic` run automatically on `web` startup. The panel is then
available at <http://127.0.0.1:8800/admin/>.

Services started by Compose:

- `db` — PostgreSQL 16
- `redis` — Celery broker + result backend
- `web` — Gunicorn (migrate → collectstatic → serve)
- `nginx` — reverse proxy (bound to `127.0.0.1:8800`)
- `celery` — background worker
- `celerybeat` — periodic task scheduler (database-backed)

## Project Layout

```
.
├── app/
│   ├── config/            # Django project: settings, urls, wsgi/asgi, celery
│   ├── core/              # Domain app: models, admin, signals, migrations, templates
│   ├── Dockerfile         # Python 3.12 + uv, locked dependencies
│   ├── manage.py
│   └── pyproject.toml     # Dependencies (uv-managed)
├── nginx/default.conf     # Reverse proxy config
├── docker-compose.yml     # Full local/prod-like stack
├── .env.example
└── .gitignore
```

## Notes

This is a sanitized public showcase extracted from a private internal tool. Database
dumps, real environment values, and deployment secrets are intentionally excluded.
Placeholder values in `docker-compose.yml` / `settings.py` (e.g. `panelpass`,
`dev-secret-key`) are development fallbacks only — always override them via `.env` in
any real deployment.
