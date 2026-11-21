#!/bin/sh
# Runs before the API starts: wait for the database, migrate, collect static files.
# The worker and beat containers skip this (RUN_SETUP=0).
set -e

if [ "${RUN_SETUP:-1}" = "1" ]; then
  python - <<'PY'
import os, time, psycopg2, urllib.parse as u
url = u.urlparse(os.environ["DATABASE_URL"])
for _ in range(60):
    try:
        psycopg2.connect(dbname=url.path[1:], user=url.username, password=url.password, host=url.hostname, port=url.port or 5432).close()
        break
    except psycopg2.OperationalError:
        time.sleep(1)
PY
  python manage.py migrate --no-input
  python manage.py collectstatic --no-input -v 0
fi

exec "$@"
