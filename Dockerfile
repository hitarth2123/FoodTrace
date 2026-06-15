# ---------------------------------------------------------------------------
# FoodTrace — Production Dockerfile
# Base: python:3.10-slim  |  WSGI: Gunicorn
# Secrets are NOT baked in — inject at runtime via environment variables.
# ---------------------------------------------------------------------------

FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY app/ ./app/
COPY config.py run.py seed_dev.py ./

# Copy and make entrypoint executable
COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x entrypoint.sh

EXPOSE 5003

CMD ["./entrypoint.sh"]
