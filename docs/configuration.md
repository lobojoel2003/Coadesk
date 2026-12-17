# Configuration

Coadesk reads every deployment setting from environment variables (a `.env` file with Docker Compose).
Commission details such as the name, signatories and certificate validity are edited in the admin under
**Commission settings**, not here.

## Django

| Variable | Default | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | none | Required unless `DJANGO_DEBUG=true`. Use 50+ random characters. |
| `DJANGO_DEBUG` | `false` | Never enable in production. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated host names. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Comma-separated origins, e.g. `https://coa.example.gov`. |
| `DATABASE_URL` | SQLite file `db.sqlite3` | `postgres://user:pass@host:5432/db` for production. |
| `DATABASE_CONN_MAX_AGE` | `60` | Seconds to keep database connections open. |
| `DJANGO_TIME_ZONE` | `America/New_York` | Used for dates on certificates and meetings. |
| `DJANGO_LANGUAGE_CODE` | `en-us` | |
| `DJANGO_STATIC_ROOT` | `staticfiles/` | Where `collectstatic` writes. |
| `DJANGO_MEDIA_ROOT` | `media/` | Uploaded photos and guideline figures. |
| `DJANGO_LOG_LEVEL` | `INFO` | |
| `COADESK_HOME` | repository root | Base folder for the defaults above when Coadesk is installed as a package. |

## Security

| Variable | Default | Notes |
|---|---|---|
| `DJANGO_SECURE_SSL_REDIRECT` | `false` | Set `true` behind HTTPS. |
| `DJANGO_SECURE_COOKIES` | `true` unless debugging | Secure session and CSRF cookies. Set `false` only for plain-HTTP trials. |
| `DJANGO_SECURE_HSTS_SECONDS` | `0` | e.g. `31536000` once HTTPS is working. |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` | `false` | Only if every subdomain is HTTPS. |
| `DJANGO_SECURE_HSTS_PRELOAD` | `false` | |

## Email

| Variable | Default |
|---|---|
| `DJANGO_EMAIL_BACKEND` | console (prints to the log) |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT` | `localhost`, `25` |
| `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD` | empty |
| `DJANGO_EMAIL_USE_TLS` | `false` |
| `DJANGO_DEFAULT_FROM_EMAIL` | `Coadesk <coadesk@localhost>` |

Applicants get a receipt, the decision and an inspection notice; the commission email address (set in
Commission settings) gets new-application and inspection notices.

## Coadesk

| Variable | Default | Notes |
|---|---|---|
| `COADESK_BASE_URL` | request host | Public URL used in emails and certificate QR codes. |
| `COADESK_SEARCH_CONFIG` | `english` | PostgreSQL text search configuration. |
| `COADESK_MAP_TILE_URL` | OpenStreetMap | Empty for no base map (district streets and footprints only). |
| `COADESK_MAP_ATTRIBUTION` | OpenStreetMap credit | Shown on the map when tiles are on. |
| `COADESK_LLM_URL` | empty | OpenAI-compatible endpoint of a local model; empty disables it. |
| `COADESK_LLM_MODEL` | `llama3.1:8b` | Model name passed to the endpoint. |
| `COADESK_LLM_TIMEOUT` | `20` | Seconds. |
| `COADESK_SERVE_MEDIA` | `true` | Serve uploads through Django. Turn off when a web server or object store serves `/media/`. |
| `COADESK_MAX_PHOTOS` | `12` | Per application. |
| `COADESK_MAX_PHOTO_MB` | `10` | Per photo. |
| `COADESK_CALENDAR_TOKEN` | empty | Enables `/staff/inspections.ics?token=…`. |

## Container

| Variable | Default | Notes |
|---|---|---|
| `PORT` | `8000` | Gunicorn port. |
| `GUNICORN_WORKERS` | `3` | |
| `GUNICORN_TIMEOUT` | `60` | Seconds. |
| `COADESK_MIGRATE_ON_START` | `true` | Run migrations when the `web` container starts. |

Container commands: `web` (default), `reminders` (send due inspection reminders once) and
`manage <command>` (any management command).
