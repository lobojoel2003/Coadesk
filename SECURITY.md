# Security policy

Coadesk handles applicants' names, contact details and photographs, so we take
security reports seriously.

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | Yes |

## Reporting a vulnerability

Please **do not** open a public issue. Use GitHub's
[private vulnerability reporting](https://github.com/lobojoel2003/Coadesk/security/advisories/new)
with a description, steps to reproduce and the version affected (shown in the site footer and at `/healthz`).
You will get an acknowledgement within a week, and a fix or mitigation plan as soon as the issue is confirmed.

## Hardening checklist for deployments

- Set a long random `DJANGO_SECRET_KEY` and keep `.env` out of version control.
- Serve over HTTPS and set `DJANGO_SECURE_SSL_REDIRECT=true` and `DJANGO_SECURE_HSTS_SECONDS`.
- Give staff accounts strong passwords; give commissioners the read-only `Commissioners` group.
- Keep the container image current; Dependabot and CodeQL run on this repository.
- Back up the PostgreSQL database and the media volume.
