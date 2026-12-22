#!/bin/sh
set -eu
echo "Applying Support Tracker migrations..."
attempt=0
until python manage.py migrate --noinput; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 12 ]; then
    echo "Database migrations failed after 12 attempts." >&2
    exit 1
  fi
  sleep 5
done
python manage.py collectstatic --noinput
python manage.py bootstrap_admin
exec "$@"
