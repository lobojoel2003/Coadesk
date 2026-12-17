# Changelog

All notable changes to Coadesk are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-12-17

First public release.

### Added

- **Online applications.** Owners pick a building on the district map, describe each part of the work
  (work type, action, elevation, existing and proposed materials, in kind or not, visibility), upload photos
  and follow the application through a private tracking link. Staff can enter paper applications the same way.
- **Live guidance before applying.** As the form is filled in, the matching guideline sections (with
  drawings), the likely review path and similar past decisions appear beside it.
- **Minor-works triage.** Each item of work is checked against the ordinance's minor-works rules and sorted into
  *no certificate needed*, *administrative approval* or *full commission review*, with the rule and reasons
  cited. Staff can override the track with a recorded reason.
- **Structured design guidelines.** Chapters and numbered sections with intent, standards, illustrations marked
  appropriate or not, the work types, elevations and actions they govern, discouraged materials and standard
  conditions of approval.
- **Guideline matching** that blends structure with PostgreSQL full-text search (stored weighted `tsvector`s
  and GIN indexes), with a plain ranking fallback on SQLite.
- **Optional local language model** (any OpenAI-compatible server such as Ollama or llama.cpp) to suggest
  guideline sections, with reasons shown to staff.
- **Self-drafting staff reports** with property summary, proposed work, review path, first-pass findings per
  cited guideline, similar past decisions, a recommendation and suggested conditions; fully editable and
  printable.
- **Decisions.** One-step administrative approval; meetings with agendas, motions and votes for full review;
  minutes drafted from the record and published once approved.
- **Certificates of appropriateness** with sequential numbers (`COA-YYYY-NNN`), conditions, guideline
  citations, expiry date, signatory and a QR code linking to a public verification page; notices of decision
  for denials.
- **Follow-up inspections** scheduled on every approval, email reminders before they are due
  (`send_inspection_reminders`), overdue tracking and a token-protected ICS calendar feed.
- **Decision archive** of every decision, searchable with highlighted matches, filterable and exported as CSV
  and JSON; `import_decisions` loads past decisions from a spreadsheet.
- **Staff dashboard** with queues for triage, administrative approval and scheduling, upcoming meetings,
  inspections due and median days to decision.
- **Roles:** commission staff, read-only commissioners and the public; Django admin for all records.
- **Alder Falls demo** (`seed_demo`): a fictional village with 34 mapped buildings, 42 guideline sections with
  original drawings, 10 minor-works rules, a decision history, live applications and meetings.
- **Operations:** Docker image (non-root, health check, Gunicorn, WhiteNoise), Docker Compose with PostgreSQL
  and an optional Ollama profile, `/healthz` reporting version, build number and commit.
- **CI/CD:** linting, tests on PostgreSQL (Python 3.12 and 3.13) and SQLite, migration and deploy checks,
  package and image builds, image publishing to GHCR on `main`, tagged releases with the wheel, sdist,
  checksums and versioned images, CodeQL and Dependabot.

[Unreleased]: https://github.com/lobojoel2003/Coadesk/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/lobojoel2003/Coadesk/releases/tag/v1.0.0
