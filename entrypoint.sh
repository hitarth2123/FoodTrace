#!/bin/sh
set -e

echo "Initializing database migrations..."
flask --app run:app db init 2>/dev/null || echo "Migrations folder already exists, skipping init."

echo "Running database migrations..."
flask --app run:app db migrate -m "auto" 2>/dev/null || echo "No new migrations detected."
flask --app run:app db upgrade

echo "Seeding roles and data..."
python seed_dev.py

echo "Starting Gunicorn..."
exec gunicorn --bind 0.0.0.0:5003 --workers 4 --timeout 120 run:app
