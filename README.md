<p align="center">
  <img src="docs/images/logo.svg" alt="Coadesk" width="88" height="88">
</p>

<h1 align="center">Coadesk</h1>

<p align="center">
  <strong>Design review for small-town historic preservation commissions.</strong><br>
  Applications, guideline matching, minor-works triage, staff reports, certificates of appropriateness,<br>
  follow-up inspections and a searchable archive of every decision, in one small Django app.
</p>

<p align="center">
  <a href="https://github.com/lobojoel2003/Coadesk/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/lobojoel2003/Coadesk/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/lobojoel2003/Coadesk/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/lobojoel2003/Coadesk?sort=semver&color=9b3b2a"></a>
  <a href="https://github.com/lobojoel2003/Coadesk/pkgs/container/coadesk"><img alt="Container image" src="https://img.shields.io/badge/image-ghcr.io%2Flobojoel2003%2Fcoadesk-2f5d50"></a>
  <a href="LICENSE"><img alt="License: AGPL-3.0-or-later" src="https://img.shields.io/badge/license-AGPL--3.0--or--later-34536d"></a>
  <img alt="Python 3.12 | 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-1d2a2c">
  <img alt="Django 5.2 LTS" src="https://img.shields.io/badge/django-5.2%20LTS-1d2a2c">
</p>

<p align="center">
  <img src="docs/images/apply-guidance.png" alt="An owner describes replacing side-elevation windows; Coadesk shows that the work qualifies for administrative approval and lists the matching guidelines with drawings." width="900">
</p>

---

## Why Coadesk

More than 3,500 local ordinances let preservation commissions approve changes to historic buildings
([Bronin and Irwin, *Minnesota Law Review*](https://journals.law.umn.edu/mlr/vol108/iss1/regulating-history)).
In small towns the commission is volunteers, and National Park Service guidance names the gap: no staff to
write minutes, draft certificates of appropriateness or check that approved work was done
([NPS](https://www.nps.gov/crps/tps/workingonthepast/problems.htm)).

Cities with staff run online portals. Wilmington, North Carolina approves minor works in 7 to 10 business days
and no longer accepts paper ([Wilmington](https://www.wilmingtonnc.gov/Development-Business/Historic-Preservation/COA-Minor-Works)).
Larger cities use general permitting systems that don't know their design guidelines; small towns use PDF forms
and email. The National Alliance of Preservation Commissions warned in 2025 that Park Service staffing cuts would
slow support to local commissions ([NAPC](https://secure-sha.org/wp-content/uploads/2025/05/Recent-Federal-Actions-Impact-on-Local-Commissions.pdf)),
and volunteers have started building their own tools, such as an index of every decision of Kingston, New York's
commission to make precedent searchable ([kingston-historic-data](https://github.com/ifyoumakeit/kingston-historic-data)).

Coadesk is the reusable tool: it takes a property owner's application, matches the work to the town's design
guidelines, sorts minor from full review, drafts the staff report and the certificate, reminds staff to inspect
the finished work, and keeps every decision searchable so the commission stays consistent.

## What it does

| | |
|---|---|
| **For owners** | Pick the building on a district map, describe the work ("replace windows on the side elevation"), upload photos, and see the matching guidelines **with pictures** and the likely review path *before* applying. Follow the application with a private link and print the certificate when it is approved. |
| **Triage** | Every item of work is checked against the ordinance's **minor-works rules** (in-kind replacement, equipment out of public view, paint color...). The result is *no certificate needed*, *administrative approval* or *full commission review*, always with the reason and the rule cited. Staff can override with a recorded reason. |
| **Guideline matching** | Guidelines are stored as **structured, numbered sections** tagged with work types, elevations, actions and discouraged materials. Matching blends that structure with **PostgreSQL full-text search** and, optionally, a **local language model**. Each citation says why it was chosen. |
| **Staff report** | A report **drafts itself**: property summary, proposed work, review path, each cited guideline with a first-pass finding (consistent, inconsistent, needs information), **similar past decisions**, a recommendation and suggested conditions. Staff edit every word. |
| **Decisions** | Staff approve minor works in one step; full-review applications go on a meeting agenda where the motion and vote are recorded. **Minutes draft themselves** from the record. |
| **Certificates** | Approval issues a numbered **certificate of appropriateness** (`COA-2026-014`) with conditions, guideline citations, expiry date and a **QR code** anyone can scan to verify it. Denials produce a notice of decision. |
| **Inspections** | Every approval schedules a **follow-up inspection**; staff and applicants get a reminder before it is due, overdue inspections surface on the dashboard, and staff can subscribe to an **ICS calendar feed**. |
| **Archive** | Every decision joins a **searchable archive of precedent**, published as CSV and JSON. Import years of past decisions from a spreadsheet on day one. |

<table>
  <tr>
    <td width="50%"><img src="docs/images/staff-dashboard.png" alt="Staff desk dashboard with queues for administrative approval, hearings and inspections"></td>
    <td width="50%"><img src="docs/images/staff-report.png" alt="Automatically drafted staff report citing guidelines with findings"></td>
  </tr>
  <tr>
    <td align="center"><sub>The staff desk: what is ready for staff approval, what needs a hearing date, which inspections are due.</sub></td>
    <td align="center"><sub>A staff report that drafts itself, with guideline citations, findings and precedent.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/certificate.png" alt="Printable certificate of appropriateness with conditions and a verification QR code"></td>
    <td width="50%"><img src="docs/images/guideline-section.png" alt="Guideline section with numbered standards and appropriate and inappropriate drawings"></td>
  </tr>
  <tr>
    <td align="center"><sub>The certificate: conditions, citations, validity, inspection date and a QR code to verify it.</sub></td>
    <td align="center"><sub>Guidelines as structured sections with numbered standards and illustrated do's and don'ts.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/decision-archive.png" alt="Searchable decision archive with highlighted matches"></td>
    <td width="50%"><img src="docs/images/meeting.png" alt="Commission meeting page for recording motions and votes"></td>
  </tr>
  <tr>
    <td align="center"><sub>Every decision, searchable, so similar cases are treated alike.</sub></td>
    <td align="center"><sub>Meetings: agenda, motions, votes and minutes drafted from the record.</sub></td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    A[Owner applies<br/>building + work + photos] --> T{Triage against<br/>minor-works rules}
    A --> M[Match guidelines<br/>structure + full-text + optional local model]
    T -->|no certificate needed| N[Staff confirms]
    T -->|administrative| S[Staff approves]
    T -->|full review| H[Commission hearing<br/>motion and vote]
    M --> R[Staff report drafts itself<br/>findings + precedent]
    R --> S
    R --> H
    S --> C[Certificate of appropriateness<br/>numbered, QR-verifiable]
    H --> C
    H -->|denied| D[Notice of decision]
    C --> I[Follow-up inspection<br/>reminders + calendar feed]
    N & C & D --> X[(Searchable decision archive)]
    X -.similar past decisions.-> R
```

## Quick start

### Try the demo with Docker

```bash
git clone https://github.com/lobojoel2003/Coadesk.git && cd Coadesk
```

```bash
cp .env.example .env
```

Edit `.env`: set `DJANGO_SECRET_KEY` to a long random string, and for a local trial set
`DJANGO_ALLOWED_HOSTS=localhost`, `DJANGO_SECURE_SSL_REDIRECT=false` and `DJANGO_SECURE_COOKIES=false`. Then:

```bash
docker compose up -d
```

```bash
docker compose exec web coadesk-entrypoint manage seed_demo --password choose-a-demo-password
```

Open <http://localhost:8000>. The demo loads the fictional **Village of Alder Falls**: 34 mapped buildings,
42 guideline sections with drawings, 10 minor-works rules, 38 past decisions, applications at every stage and two
meetings. Sign in as `staff` (commission staff), `commissioner` (read-only member) or `admin` (superuser) with the
password you chose.

### Run it locally for development

Python 3.12 or newer. SQLite works for a quick look; PostgreSQL gives the real full-text search.

```bash
python -m venv .venv && . .venv/bin/activate
```

```bash
pip install -r requirements-dev.txt && pip install -e .
```

```bash
export DJANGO_DEBUG=true
```

```bash
python manage.py migrate && python manage.py seed_demo --password demo-pass-2026
```

```bash
python manage.py runserver
```

To use PostgreSQL, set `DATABASE_URL=postgres://user:password@localhost:5432/coadesk` before migrating.

## Adapting Coadesk to your town

Everything town-specific is data you edit in the admin (`/admin/`), not code:

1. **Commission settings**: name, ordinance citation, chair and staff signatories, certificate validity,
   inspection timing, appeal notice and map center.
2. **Properties**: addresses, historic status (landmark, contributing, non-contributing), style, date, photo
   and an optional GeoJSON footprint for the map.
3. **Design guidelines**: chapters and numbered sections. Each section has its intent, one standard per line,
   the work types, elevations and actions it governs, the materials it discourages, the condition staff usually
   attach, and illustrations marked appropriate or not. See [docs/guidelines.md](docs/guidelines.md).
4. **Minor-works rules**: the ordinance's list of work staff may approve (or that needs no certificate), with
   conditions such as "in kind only" or "not visible from the street".
5. **Past decisions**: import a spreadsheet so precedent is searchable from day one:

   ```bash
   python manage.py import_decisions past-decisions.csv --map decided_on="Meeting date" --map summary=Description
   ```

   See [docs/importing.md](docs/importing.md).

### Optional: a local language model

Coadesk never needs a model. If you run one locally (Ollama, llama.cpp, vLLM, LM Studio), point
`COADESK_LLM_URL` at its OpenAI-compatible endpoint and it will re-read the shortlist of guideline sections
for each application and suggest the ones that apply, with a reason staff can see. Applicant data never leaves
your server. See [docs/local-model.md](docs/local-model.md).

## Configuration

All settings are environment variables; the full list is in [docs/configuration.md](docs/configuration.md).
The essentials:

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Required in production. |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Your domain. |
| `DATABASE_URL` | PostgreSQL connection (SQLite if unset). |
| `COADESK_BASE_URL` | Public URL used in emails and certificate QR codes. |
| `DJANGO_EMAIL_*` | SMTP for applicant and staff notifications. |
| `COADESK_MAP_TILE_URL` | Base map tiles; empty for an offline plan view. |
| `COADESK_LLM_URL`, `COADESK_LLM_MODEL` | Optional local model. |
| `COADESK_CALENDAR_TOKEN` | Enables the inspections calendar feed. |

Schedule the daily inspection reminders with cron, a systemd timer or your container platform:

```bash
docker compose run --rm web reminders
```

## Architecture

| Layer | Choice |
|---|---|
| Web | Django 5.2 LTS, server-rendered templates, a little vanilla JavaScript, no build step |
| Data | PostgreSQL 16 with stored weighted `tsvector`s and GIN indexes; SQLite fallback for trials |
| Map | Leaflet (vendored), district boundary, streets and footprints from GeoJSON |
| Files | Uploads on disk (or any Django storage); static files by WhiteNoise |
| Certificates | Print-ready HTML (save as PDF from the browser) with a `segno` QR code |
| Model | Optional, any OpenAI-compatible local server; nothing leaves the machine |
| Runtime | Gunicorn in a non-root Docker image with a health check at `/healthz` |

```
coadesk/
├── config/        settings, URLs, WSGI
├── core/          commission settings, dashboard, search, permissions, demo data
├── properties/    district, buildings, map GeoJSON
├── guidelines/    work types, sections, figures, minor-works rules, triage, matching, local model
├── applications/  intake, review workflow, staff reports, decisions, certificates, inspections
├── meetings/      agendas, votes, minutes
└── archive/       decision archive, precedent search, CSV import, open-data export
```

Roles: **commission staff** (the `Commission staff` group or Django staff users) run the review;
**commissioners** (the `Commissioners` group) can read everything to prepare for meetings; applicants need no account.

## Versions, builds and releases

Coadesk follows [Semantic Versioning](https://semver.org/). The version lives in `coadesk/__init__.py`;
releases are tagged `vMAJOR.MINOR.PATCH` and described in [CHANGELOG.md](CHANGELOG.md).

Every CI run is a numbered **build**. The build number, commit and build date are baked into each Docker image
(as OCI labels and environment variables) and shown in the site footer and at `/healthz`:

```json
{"status": "ok", "database": "ok", "version": "1.0.0", "build": "42", "commit": "3f9c2e1…", "date": "2026-12-17T09:00:00Z"}
```

| Event | What CI/CD does |
|---|---|
| Pull request | Lint (Ruff), tests on PostgreSQL 16 (Python 3.12 and 3.13) and SQLite, migration and deploy checks, package and Docker builds |
| Push to `main` | All of the above, then publishes `ghcr.io/lobojoel2003/coadesk:edge`, `:build-<n>` and `:sha-<commit>` |
| Tag `v1.2.3` | Verifies the tag matches the package version, runs the tests, publishes `:1.2.3`, `:1.2`, `:1` and `:latest`, and creates the GitHub release with the wheel, sdist and changelog notes |

To cut a release: update `__version__` and `CHANGELOG.md`, merge, then tag:

```bash
git tag -a v1.1.0 -m "Coadesk 1.1.0" && git push origin v1.1.0
```

## Development

```bash
pytest
```

```bash
ruff check . && ruff format --check .
```

Tests run against whatever `DATABASE_URL` points to; CI runs them on both PostgreSQL and SQLite. The README
screenshots come from `scripts/screenshots.js` run against the demo (compressed with
`scripts/optimize_images.py`), and the demo drawings from `scripts/render_demo_art.py`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and [SECURITY.md](SECURITY.md) to report a vulnerability.

## License

Coadesk is free software under the [GNU Affero General Public License v3.0 or later](LICENSE). If you run a
modified version for others over a network, you must offer them its source. Leaflet is included under its BSD
2-Clause license. The Alder Falls demo town, its guidelines and drawings are fictional and original; replace them
with your commission's own.
