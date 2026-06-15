"""
run.py — Application entry point for FoodTrace.

Development usage:
    python run.py

Production usage (via Gunicorn):
    gunicorn --bind 0.0.0.0:5000 run:app
"""

import os
from app import create_app

app = create_app(os.environ.get("APP_CONFIG", "development"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5003)))
