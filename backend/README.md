# RESCUE360 Backend (FastAPI)

Phase 1 delivers the core backend foundation:
- **13-table relational schema** (SQLAlchemy 2.0 + Alembic migrations)
- **JWT authentication** (`bcrypt` password hashing, short-lived access tokens + refresh tokens)
- **Role-Based Access Control (RBAC)** for `victim`, `responder`, and `admin`
- **Audit logging** for registration and login (without storing passwords or secrets)
- **Database portability**: runs on local SQLite for quick development, and switches to **Neon PostgreSQL** by updating `DATABASE_URL` in `.env`

## Quick Start (Local Development)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Generate a random JWT_SECRET_KEY in .env
alembic upgrade head             # Create all 13 database tables
uvicorn app.main:app --reload --port 8000
```

Interactive API docs (Swagger UI): `http://127.0.0.1:8000/docs`  
Health check: `http://127.0.0.1:8000/health`

## Switching to Neon PostgreSQL

1. Create a PostgreSQL database on [Neon](https://neon.tech).
2. In `.env`, replace `DATABASE_URL` with your Neon connection string:
   ```env
   DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME?sslmode=require
   ```
3. Run `alembic upgrade head` — all 13 tables, keys, constraints, and indexes are created automatically.

## Seeding an Admin Account

Public registration (`/auth/register`) only allows `victim` and `responder` roles for security. Create an admin account from the command line:

```bash
SEED_ADMIN_EMAIL=admin@rescue360.local \
SEED_ADMIN_PASSWORD='UseAStrongPassword!' \
.venv/bin/python scripts/seed_admin.py
```

## Running Tests

```bash
pytest -v
```
