#!/bin/sh
set -e

# Apply database migrations automatically (fakes 0001_initial cleanly when initialized via db/init.sql)
python manage.py migrate --fake-initial --noinput

# Collect static files for WhiteNoise (Swagger UI, DRF static assets)
python manage.py collectstatic --noinput

# Execute main server command (default: gunicorn binding to 0.0.0.0:8000)
exec "$@"
