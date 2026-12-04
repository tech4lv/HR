# Horilla HRMS — Custom HR

A customized Human Resource Management System (HRMS) based on [Horilla](https://github.com/horilla/horilla-hr). This project centralizes employee, attendance, leave, payroll, recruitment, project, asset, helpdesk, and performance workflows in one Django application.

[![Python](https://img.shields.io/badge/Python-3.12%20%E2%80%94%203.14-blue)](https://www.python.org/downloads/)
[![Django](https://img.shields.io/badge/Django-5.2-green)](https://www.djangoproject.com/)
[![License](https://img.shields.io/badge/License-LGPL%20v2.1-blue)](LICENSE)

> **GitHub repository:** https://github.com/tech4lv/HR.git

## Overview

The system provides a web interface for HR staff and employees, plus REST APIs for mobile applications and server-to-server integrations.

### Main modules

- Employee management and organizational structure
- Role-aware dashboards and HR/ESS navigation
- Attendance, clock-in/out, overtime, schedules, and geofencing
- Leave requests, allocations, approvals, and cancellation workflows
- Payroll contracts, payslips, allowances, deductions, loans, and reimbursements
- Recruitment, onboarding, offboarding, and candidate tracking
- Performance objectives, feedback, and key results
- Projects, tasks, assets, notifications, and helpdesk
- API keys and payroll summary integrations
- Master data import, reports, automation, and audit records

## Technology stack

| Component | Technology |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Database | PostgreSQL in production; SQLite is available for local/testing use |
| Cache | Redis |
| Task scheduler | Django APScheduler |
| Web server | Gunicorn |
| Reverse proxy | Nginx |
| Containers | Docker and Docker Compose |
| API documentation | Swagger/OpenAPI and ReDoc |
| Authentication | Django sessions, JWT access/refresh tokens, and API keys |

## System architecture

```text
Browser / Mobile / External System
              |
              v
     HTTPS / Nginx / Load Balancer
              |
              v
  Django + Django REST Framework
              |
      +-------+-------+
      |               |
  PostgreSQL         Redis
      |
 Scheduler process
```

- The **web service** serves the application and handles HTTP requests.
- The **scheduler** runs background jobs such as leave resets, reminders, payslip tasks, and history cleanup.
- **PostgreSQL** stores system and employee records.
- **Redis** provides caching and, when configured, supporting application state.
- **Nginx** serves static files and proxies requests to Django in production.

## Quick start with Docker

### Development

Requirements:

- Docker Desktop
- Docker Compose

Run:

```powershell
docker compose up --build
```

Open:

```text
http://localhost:8000
```

The development stack includes the web application, PostgreSQL, Redis, and scheduler.

Stop the system:

```powershell
docker compose down
```

### Production

Production deployment uses `docker-compose.prod.yml` and a `.env` file.

```powershell
Copy-Item .env.dist .env
notepad .env
```

At minimum, configure:

```dotenv
SECRET_KEY=<long-random-secret>
DB_INIT_PASSWORD=<strong-init-password>
ALLOWED_HOSTS=<your-domain>
CSRF_TRUSTED_ORIGINS=https://<your-domain>
DATABASE_URL=postgres://horilla_user:<password>@db:5432/horilla_db
REDIS_PASSWORD=<strong-redis-password>
REDIS_URL=redis://:<strong-redis-password>@redis:6379/0
HORILLA_ENV=production
DEBUG=False
TIME_ZONE=Asia/Singapore
SECURE_SSL_REDIRECT=True
```

Start the production stack:

```powershell
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Use HTTPS with a real domain and configure DNS, TLS certificates, firewall rules, database backups, media backups, and scheduler monitoring before production use.

## Manual setup on Windows

Requirements:

- Python 3.12, 3.13, or 3.14
- PostgreSQL or SQLite
- Redis, optional

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.dist .env
python manage.py migrate
python manage.py compilemessages
python manage.py collectstatic
python manage.py runserver
```

Run the scheduler in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py run_scheduler
```

The scheduler is required for automated jobs. It should run once in production, not as multiple replicas.

## Environment configuration

Copy `.env.dist` to `.env`, then configure the required values.

| Setting | Purpose |
|---|---|
| `SECRET_KEY` | Cryptographic signing key; keep it private |
| `DEBUG` | Enable only for local development |
| `ALLOWED_HOSTS` | Domains permitted to access Django |
| `CSRF_TRUSTED_ORIGINS` | Trusted browser origin with scheme |
| `DATABASE_URL` | PostgreSQL or SQLite connection string |
| `REDIS_URL` | Optional cache and Redis connection |
| `DB_INIT_PASSWORD` | Password used for first-database initialization |
| `TIME_ZONE` | Application timezone |
| `HORILLA_ENV` | Set to `production` for production security behavior |
| `SECURE_SSL_REDIRECT` | Redirect HTTP traffic to HTTPS |
| `HORILLA_TRUSTED_PROXIES` | Reverse proxies trusted for forwarded client addresses |

## API configuration

The REST API is built with Django REST Framework.

| Item | Value |
|---|---|
| Production base URL | `https://<domain>/api/v1` |
| Legacy alias | `https://<domain>/api` |
| JWT header | `Authorization: Bearer <access_token>` |
| API-key header | `Authorization: Bearer <api_key>` or `X-API-Key: <api_key>` |
| Swagger UI | `/api/v1/docs/` |
| ReDoc | `/api/v1/redoc/` |
| OpenAPI JSON | `/api/v1/swagger.json/` |
| Access-token lifetime | 60 minutes |
| Refresh-token lifetime | 30 days |

The `/api/v1/` prefix is the primary API version. `/api/` remains available for compatibility with existing clients.

### Authentication flow

1. Send username and password to `POST /api/v1/auth/login/`.
2. Receive an access token and refresh token.
3. Send the access token in the bearer header for protected endpoints.
4. Refresh the access token through `POST /api/v1/auth/refresh/`.
5. Invalidate the refresh token through `POST /api/v1/auth/logout/`.

Example:

```powershell
curl.exe -X POST "https://<domain>/api/v1/auth/login/" `
  -H "Content-Type: application/json" `
  -d '{"username":"admin","password":"strong-password"}'
```

### API-key integration flow

API keys are designed for server-to-server integrations, not browser or mobile user login.

1. Open `/api-keys/` as an authorized administrator.
2. Generate a key and copy it immediately.
3. Store it in environment variables or a secret manager.
4. Send the key as a bearer or `X-API-Key` header.
5. Disable or revoke the key when it is no longer needed.

## Main endpoints

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login/` | Login and obtain JWT tokens |
| POST | `/api/v1/auth/refresh/` | Refresh access and refresh tokens |
| POST | `/api/v1/auth/logout/` | Blacklist the refresh token |
| GET/POST | `/api/v1/auth/reset-password/` | Change password |

### Core modules

| Module | Base endpoint |
|---|---|
| Base records | `/api/v1/base/` |
| Employees | `/api/v1/employee/` |
| Attendance | `/api/v1/attendance/` |
| Leave | `/api/v1/leave/` |
| Payroll | `/api/v1/payroll/` |
| Assets | `/api/v1/asset/` |
| Notifications | `/api/v1/notifications/` |
| Helpdesk | `/api/v1/helpdesk/` |
| Projects | `/api/v1/project/` |
| Onboarding | `/api/v1/onboarding/` |
| Offboarding | `/api/v1/offboarding/` |
| Recruitment | `/api/v1/recruitment/` |
| Performance | `/api/v1/pms/` |
| Mobile aggregates | `/api/v1/mobile/` |

### Payroll summary

```text
GET /api/v1/payroll-summary/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
```

Example:

```powershell
curl.exe "https://<domain>/api/v1/payroll-summary/?start_date=2026-12-01&end_date=2026-12-31" `
  -H "Authorization: Bearer hrm_<generated-key>"
```

The response is a reporting summary that includes employee, attendance, leave, department, position, schedule, resignation, and project-related information.

Complete route details, payloads, and schemas should be verified through `/api/v1/docs/`.

## Typical API process

```text
Client request
  -> HTTPS and route matching
  -> Authentication (JWT, API key, or anonymous access)
  -> Throttle and permission checks
  -> DRF serializer validation
  -> Django model/database operation
  -> JSON response
```

Standard HTTP responses include:

| Status | Meaning |
|---|---|
| 200 | Successful read or update |
| 201 | Resource created |
| 204 | Resource deleted |
| 400 | Invalid or missing data |
| 401 | Missing or invalid credentials |
| 403 | Insufficient permission |
| 404 | Resource not found |
| 429 | Request limit exceeded |
| 500 | Unexpected server error |

## Operational endpoints

| Endpoint | Purpose | Access |
|---|---|---|
| `/health/` | Basic application liveness | Public |
| `/ready/` | Database, cache, and scheduler readiness | Public |
| `/metrics/` | Scheduler metrics | Staff user |

```powershell
curl.exe http://localhost:8000/health/
curl.exe http://localhost:8000/ready/
```

## Testing

Run the API test suite:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py test horilla_api.tests
```

Important security and integration tests cover:

- Login lockout and API throttling
- JWT login, refresh, and revocation
- API version compatibility
- Employee and tenant scoping
- Write-target scoping
- Attendance geofencing and permissions
- Leave approval and allocation rules
- Pagination and mobile API responses
- API access without browser sessions

## Development methodology

This project can be documented using an **Agile/Iterative Software Development Life Cycle (SDLC)**.

| Phase | Documentation and activities |
|---|---|
| Planning | Gather requirements, identify HR roles, and prioritize features |
| Analysis | Define workflows, permissions, API inputs, and validation rules |
| Design | Design Django models, serializers, routes, database relationships, and UI |
| Implementation | Develop modules, migrations, views, templates, and integrations |
| Testing | Run unit, integration, security, permission, and API tests |
| Deployment | Configure Docker, PostgreSQL, Redis, HTTPS, monitoring, and backups |
| Maintenance | Review logs, fix defects, apply updates, collect feedback, and plan iterations |

Detailed API and 10-minute video-defense documentation is available in:

- [`docs/API_ENDPOINTS.md`](docs/API_ENDPOINTS.md)

## Security guidelines

- Always use HTTPS in production.
- Set `DEBUG=False` and `HORILLA_ENV=production`.
- Never commit `.env`, API keys, database passwords, or private certificates.
- Restrict SSH access to trusted administrator addresses.
- Do not expose PostgreSQL, Redis, or internal scheduler ports publicly.
- Store JWT refresh tokens and API keys securely.
- Rotate secrets and revoke API keys after integration changes.
- Back up PostgreSQL and media storage regularly.
- Review audit records and application logs regularly.

## Documentation

- API endpoints: [`docs/API_ENDPOINTS.md`](docs/API_ENDPOINTS.md)
- Docker guide: [`docker/README.md`](docker/README.md)
- Deployment compose: [`docker-compose.prod.yml`](docker-compose.prod.yml)
- Environment template: [`.env.dist`](.env.dist)
- Contributing guide: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Security policy: [`SECURITY.md`](SECURITY.md)
- License: [`LICENSE`](LICENSE)

## License

This customized project retains the upstream LGPL v2.1 license. See [`LICENSE`](LICENSE) for details.

## Repository

```text
https://github.com/tech4lv/HR.git
```

For contributions, create a feature branch, document the change, add tests, and submit a pull request.
