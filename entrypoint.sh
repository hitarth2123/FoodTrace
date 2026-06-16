#!/bin/sh
set -e

echo "Initializing database migrations..."
flask --app run:app db init 2>/dev/null || echo "Migrations folder already exists, skipping init."

echo "Clearing stale migration revision..."
python -c "
from run import app
from app import db
from sqlalchemy import text
with app.app_context():
    try:
        with db.engine.connect() as conn:
            conn.execute(text('DELETE FROM alembic_version'))
            conn.commit()
        print('Cleared alembic_version table.')
    except Exception as e:
        print(f'Could not clear alembic_version: {e}')
"

echo "Running database migrations..."
flask --app run:app db migrate -m "auto" 2>/dev/null || echo "No new migrations detected."
flask --app run:app db upgrade

echo "Seeding roles and data..."
python seed_dev.py

echo "Starting Gunicorn..."
exec gunicorn --bind 0.0.0.0:5003 --workers 4 --timeout 120 run:app
