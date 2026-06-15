# FoodTrace — Farm-to-Fork Supply Chain Tracker

A RESTful API for end-to-end food traceability, built with Flask, SQLAlchemy, and JWT-based role access control. Tracks farms, food batches, and shipments from origin to destination with temperature logging and analytics.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Running with Docker](#running-with-docker)
- [Database Migrations](#database-migrations)
- [Seeding the Database](#seeding-the-database)
- [API Reference](#api-reference)
- [Role-Based Access Control](#role-based-access-control)
- [Login Credentials](#login-credentials)
- [Testing](#testing)

---

## Features

- JWT authentication with access/refresh token flow and logout blocklist
- Role-based access control (RBAC) with four distinct roles
- Full CRUD for Farms, Food Batches, and Shipments
- Temperature log appending on shipment updates
- Analytics dashboard with date-range filtering (admin/auditor only)
- Property-based testing with Hypothesis for correctness guarantees
- Docker Compose setup with PostgreSQL for production-like environments
- Flask-Migrate for database schema versioning

---

## Tech Stack

| Layer         | Technology                          |
|---------------|-------------------------------------|
| Framework     | Flask 3.0                           |
| ORM           | Flask-SQLAlchemy 3.1 + Flask-Migrate |
| Auth          | Flask-JWT-Extended 4.6              |
| Password Hash | Flask-Bcrypt                        |
| Database      | SQLite (dev) / PostgreSQL 15 (prod) |
| Testing       | pytest, pytest-flask, Hypothesis    |
| Container     | Docker + Docker Compose             |
| WSGI Server   | Gunicorn                            |

---

## Project Structure

```
foodtrace/
├── app/
│   ├── __init__.py              # Application factory, extension init, blueprints
│   ├── models.py                # ORM models: Role, User, TokenBlocklist, Farm, FoodBatch, Shipment
│   ├── auth/
│   │   ├── decorators.py        # @admin_required, @roles_required RBAC decorators
│   │   └── routes.py            # POST /auth/login, /auth/logout, /auth/refresh
│   ├── operations/
│   │   ├── routes.py            # Blueprint registration
│   │   ├── farms.py             # CRUD: GET/POST/PUT/DELETE /operations/farms
│   │   ├── batches.py           # CRUD: GET/POST/PUT/DELETE /operations/batches
│   │   └── shipments.py         # CRUD: GET/POST/PUT/DELETE /operations/shipments
│   ├── analytics/
│   │   └── routes.py            # GET /analytics/dashboard
│   └── templates/
│       └── index.html           # Web UI entry point
├── tests/
│   ├── conftest.py              # Shared pytest fixtures (app, client, tokens)
│   ├── unit/
│   │   ├── test_auth.py         # Auth endpoint unit tests
│   │   ├── test_models.py       # ORM model unit tests
│   │   ├── test_operations.py   # Farm/batch/shipment endpoint unit tests
│   │   └── test_analytics.py    # Analytics endpoint unit tests
│   └── property/
│       ├── test_auth_props.py      # Hypothesis property tests for auth
│       ├── test_shipment_props.py  # Hypothesis property tests for shipments
│       └── test_analytics_props.py # Hypothesis property tests for analytics
├── migrations/                  # Alembic migration scripts
├── instance/
│   └── foodtrace_dev.db         # SQLite dev database (git-ignored in production)
├── config.py                    # DevelopmentConfig, TestingConfig, ProductionConfig
├── run.py                       # Entry point (python run.py / gunicorn run:app)
├── seed_dev.py                  # Dev seed script (roles + sample users)
├── docker-compose.yml           # PostgreSQL + web service definitions
├── Dockerfile                   # Production container image
├── requirements.txt             # Python dependencies
└── .env.example                 # Environment variable template
```

---

## Getting Started

### Prerequisites

- Python 3.11+
- pip

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run in development mode

```bash
python run.py
```

The API will be available at `http://localhost:5000`.

---

## Configuration

Configuration is environment-driven via the `APP_CONFIG` environment variable.

| Config Name   | Class               | Database              | Debug |
|---------------|---------------------|-----------------------|-------|
| `development` | `DevelopmentConfig` | SQLite (local file)   | On    |
| `testing`     | `TestingConfig`     | SQLite (in-memory)    | Off   |
| `production`  | `ProductionConfig`  | PostgreSQL (required) | Off   |

Copy `.env.example` to `.env` and fill in the required values for production:

```bash
cp .env.example .env
```

Required production environment variables:

| Variable       | Description                     |
|----------------|---------------------------------|
| `DATABASE_URL` | PostgreSQL connection string    |
| `JWT_SECRET_KEY` | JWT signing secret            |
| `SECRET_KEY`   | Flask session signing secret    |

---

## Running with Docker

```bash
docker-compose up --build
```

This starts:
- `db` — PostgreSQL 15 with a persistent volume
- `web` — Gunicorn app server on port `5000`

---

## Database Migrations

```bash
# Initialise (first time only)
flask db init

# Generate a migration after model changes
flask db migrate -m "description"

# Apply pending migrations
flask db upgrade
```

---

## Seeding the Database

Seed the four canonical roles:

```bash
flask seed-roles
```

Seed roles and sample users for development:

```bash
python seed_dev.py
```

---

## API Reference

All endpoints (except `POST /auth/login`) require a Bearer token in the `Authorization` header.

### Authentication

| Method | Endpoint         | Description                          | Auth Required |
|--------|------------------|--------------------------------------|---------------|
| POST   | `/auth/login`    | Returns access + refresh JWT tokens  | No            |
| POST   | `/auth/logout`   | Revokes the current access token     | Yes           |
| POST   | `/auth/refresh`  | Issues a new access token            | Refresh token |

#### Login request body

```json
{ "username": "admin", "password": "Admin1234!" }
```

#### Login response

```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "user_id": 1,
  "role": "system_admin"
}
```

---

### Farms

| Method | Endpoint                  | Description              | Roles Permitted                   |
|--------|---------------------------|--------------------------|-----------------------------------|
| GET    | `/operations/farms`       | List all farms           | All authenticated users           |
| POST   | `/operations/farms`       | Create a farm            | system_admin, farm_manager        |
| GET    | `/operations/farms/<id>`  | Get a farm by ID         | All authenticated users           |
| PUT    | `/operations/farms/<id>`  | Update a farm            | system_admin, farm_manager        |
| DELETE | `/operations/farms/<id>`  | Delete a farm            | system_admin (blocked if batches exist) |

---

### Food Batches

| Method | Endpoint                    | Description               | Roles Permitted                   |
|--------|-----------------------------|---------------------------|-----------------------------------|
| GET    | `/operations/batches`       | List all batches          | All authenticated users           |
| POST   | `/operations/batches`       | Create a batch            | system_admin, farm_manager        |
| GET    | `/operations/batches/<id>`  | Get a batch by ID         | All authenticated users           |
| PUT    | `/operations/batches/<id>`  | Update a batch            | system_admin, farm_manager        |
| DELETE | `/operations/batches/<id>`  | Delete a batch            | system_admin (blocked if shipments exist) |

---

### Shipments

| Method | Endpoint                       | Description                        | Roles Permitted            |
|--------|--------------------------------|------------------------------------|----------------------------|
| GET    | `/operations/shipments`        | List all shipments                 | All authenticated users    |
| POST   | `/operations/shipments`        | Create a shipment                  | system_admin, logistics    |
| GET    | `/operations/shipments/<id>`   | Get a shipment by ID               | All authenticated users    |
| PUT    | `/operations/shipments/<id>`   | Update shipment / append temp log  | system_admin, logistics    |
| DELETE | `/operations/shipments/<id>`   | Delete a shipment                  | system_admin               |

Valid shipment statuses: `pending`, `in_transit`, `delivered`, `cancelled`

---

### Analytics

| Method | Endpoint                 | Description                                            | Roles Permitted         |
|--------|--------------------------|--------------------------------------------------------|-------------------------|
| GET    | `/analytics/dashboard`   | Aggregate counts for farms, batches, and shipments     | system_admin, auditor   |

Optional query parameters: `start_date` (YYYY-MM-DD), `end_date` (YYYY-MM-DD)

---

## Role-Based Access Control

| Role           | Farms         | Batches       | Shipments     | Analytics | Admin Ops |
|----------------|---------------|---------------|---------------|-----------|-----------|
| `system_admin` | Full CRUD     | Full CRUD     | Full CRUD     | Yes       | Yes       |
| `farm_manager` | Create/Update | Create/Update | Read          | No        | No        |
| `logistics`    | Read          | Read          | Create/Update | No        | No        |
| `auditor`      | Read          | Read          | Read          | Yes       | No        |

---

## Login Credentials

These credentials are seeded by `seed_dev.py` for local development use.

| Username  | Password    | Role           |
|-----------|-------------|----------------|
| `admin`   | `Admin1234!` | system_admin  |
| `farmgr`  | `Farm1234!`  | farm_manager  |
| `logist`  | `Logi1234!`  | logistics     |
| `auditor` | `Audi1234!`  | auditor       |

---

## Testing

Run the full test suite:

```bash
pytest
```

Run only unit tests:

```bash
pytest tests/unit
```

Run only property-based tests:

```bash
pytest tests/property
```

Run with verbose output:

```bash
pytest -v
```

### Test Structure

- **Unit tests** (`tests/unit/`) — verify specific endpoint behaviour, validation rules, and error conditions
- **Property tests** (`tests/property/`) — use [Hypothesis](https://hypothesis.readthedocs.io/) to verify correctness properties across randomised inputs (minimum 100 iterations per property)
