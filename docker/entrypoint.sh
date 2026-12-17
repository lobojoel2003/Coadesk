#!/bin/sh
# Coadesk container entrypoint.
#   web        migrate, then serve with Gunicorn (default)
#   reminders  send due inspection reminders once (run daily from a scheduler)
#   manage ... run any Django management command
set -e

case "${1:-web}" in
  web)
    if [ "${COADESK_MIGRATE_ON_START:-true}" = "true" ]; then
      python manage.py migrate --noinput
    fi
    exec gunicorn coadesk.config.wsgi:application \
      --bind "0.0.0.0:${PORT:-8000}" \
      --workers "${GUNICORN_WORKERS:-3}" \
      --timeout "${GUNICORN_TIMEOUT:-60}" \
      --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
      --access-logfile - --error-logfile -
    ;;
  reminders)
    exec python manage.py send_inspection_reminders
    ;;
  manage)
    shift
    exec python manage.py "$@"
    ;;
  *)
    exec "$@"
    ;;
esac
