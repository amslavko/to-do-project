#!/bin/sh
# Applies DB migrations before starting the API, so a fresh database
# (new docker volume) gets all tables automatically.
set -e

echo "Applying database migrations..."
flask db upgrade

exec flask run --host=0.0.0.0 --port=5000
