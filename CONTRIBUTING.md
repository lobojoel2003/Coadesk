# Contributing to Coadesk

Thank you for helping small commissions do their work. Bug reports, guideline
templates, translations and code are all welcome.

## Getting set up

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
export DJANGO_DEBUG=true
python manage.py migrate && python manage.py seed_demo --password demo-pass-2026
python manage.py runserver
```

Use PostgreSQL (`DATABASE_URL=postgres://...`) when you work on search; SQLite is fine for everything else.

## Before you open a pull request

```bash
ruff check . && ruff format --check .
pytest
```

- Add or update tests for behaviour you change. CI runs the suite on PostgreSQL and SQLite.
- Run `python manage.py makemigrations` if you change a model, and commit the migration.
- Keep the interface plain-spoken: owners and volunteers are the audience, not planners.
- Note user-facing changes under **Unreleased** in `CHANGELOG.md`.

## Releasing (maintainers)

1. Move the **Unreleased** notes into a new version section in `CHANGELOG.md`.
2. Bump `__version__` in `coadesk/__init__.py` following Semantic Versioning.
3. Merge to `main`, then tag: `git tag -a vX.Y.Z -m "Coadesk X.Y.Z" && git push origin vX.Y.Z`.

The release workflow checks that the tag, version and changelog agree, runs the tests, publishes the container
image and creates the GitHub release with the wheel, sdist and checksums.

## Code of conduct

Be kind and assume good faith. Harassment of any kind is not tolerated; maintainers may remove comments or
contributors that make the project unwelcoming.
