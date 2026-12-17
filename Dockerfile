# syntax=docker/dockerfile:1.7
# Coadesk production image: Python 3.13, Gunicorn, static files served by WhiteNoise.

ARG PYTHON_IMAGE=python:3.13-slim
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

FROM base AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt
COPY pyproject.toml README.md LICENSE manage.py ./
COPY coadesk ./coadesk
RUN pip install --prefix=/install --no-deps .

FROM base AS runtime
ARG VERSION=dev
ARG BUILD_NUMBER=local
ARG GIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="Coadesk" \
      org.opencontainers.image.description="Design review for small-town historic preservation commissions" \
      org.opencontainers.image.source="https://github.com/lobojoel2003/Coadesk" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      io.coadesk.build-number="${BUILD_NUMBER}"

ENV COADESK_BUILD_NUMBER=${BUILD_NUMBER} \
    COADESK_GIT_SHA=${GIT_SHA} \
    COADESK_BUILD_DATE=${BUILD_DATE} \
    DJANGO_STATIC_ROOT=/app/staticfiles \
    DJANGO_MEDIA_ROOT=/app/media \
    PORT=8000

RUN groupadd --system coadesk && useradd --system --gid coadesk --home /app coadesk
COPY --from=build /install /usr/local
WORKDIR /app
COPY manage.py ./
COPY docker/entrypoint.sh /usr/local/bin/coadesk-entrypoint
RUN chmod 0755 /usr/local/bin/coadesk-entrypoint \
 && mkdir -p /app/media /app/staticfiles \
 && DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput -v0 \
 && chown -R coadesk:coadesk /app

USER coadesk
EXPOSE 8000
VOLUME ["/app/media"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/healthz', timeout=4)" || exit 1

ENTRYPOINT ["coadesk-entrypoint"]
CMD ["web"]
