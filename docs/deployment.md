# Deploying Coadesk

A small commission needs one small server: 1 vCPU and 1–2 GB of RAM is plenty (more if you run a local model).

## Docker Compose (recommended)

```bash
git clone https://github.com/lobojoel2003/Coadesk.git && cd Coadesk
```

```bash
cp .env.example .env
```

Fill in `.env` (secret key, host names, email), then:

```bash
docker compose up -d
```

```bash
docker compose exec web coadesk-entrypoint manage createsuperuser
```

Put a TLS-terminating reverse proxy (Caddy, nginx, Traefik or your host's load balancer) in front of port 8000
and set `DJANGO_SECURE_SSL_REDIRECT=true`. The container trusts `X-Forwarded-Proto` from the proxy.

### Images and versions

Images are published to `ghcr.io/lobojoel2003/coadesk`:

| Tag | Meaning |
|---|---|
| `1.0.0`, `1.0`, `1`, `latest` | Releases |
| `edge` | Latest build of `main` |
| `build-<n>`, `sha-<commit>` | A specific build |

Pin a release in production with `COADESK_VERSION=1.0.0` in `.env`. Upgrading is pulling the new tag and
restarting; migrations run on start.

```bash
docker compose pull && docker compose up -d
```

## Daily inspection reminders

Run once a day, for example from cron on the host:

```
15 7 * * *  cd /srv/coadesk && docker compose run --rm web reminders
```

## Backups

Back up the database and the media volume:

```bash
docker compose exec db pg_dump -U coadesk coadesk > coadesk-$(date +%F).sql
```

```bash
docker run --rm -v coadesk_media:/media -v "$PWD":/backup alpine tar czf /backup/media-$(date +%F).tgz -C /media .
```

## Without Docker

Install the wheel from a release (or `pip install .`), set the environment variables, then:

```bash
coadesk migrate && coadesk collectstatic --noinput
```

```bash
gunicorn coadesk.config.wsgi:application --bind 0.0.0.0:8000
```

The `coadesk` command is `manage.py` for an installed package.

## Health and version

`GET /healthz` returns the status, database connectivity, version, build number, commit and build date,
suitable for uptime monitors and container health checks.
