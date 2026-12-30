<<<<<<< HEAD
# rescue360-ai-emergency-response
RESCUE360 is an AI-powered intelligent emergency response platform designed to save lives during critical moments.with one-tap SOS,tanglish voice reporting,AI- based severity triage,auto crash detection,and live location tracking,the system instantly connects victims to the nearest ambulance,hospital,blood donor,flutter,firebase,fastapi,ai,maps
=======
# RESCUE360 — Intelligent Emergency Response & Rescue Platform

> *"Every Second Matters. Every Life Counts."*

RESCUE360 is a complete, safety-first emergency coordination platform built around **The Beacon** high-contrast design system (`#07142B` Night Navy, `#10233F` Raised Surface, `#FF3B47` Rescue Red strictly for emergencies, `#27D3B5` Safe Teal, `#FFB547` Warning Amber).

## Repository Structure

| Folder | Description |
| :--- | :--- |
| `/backend` | Python FastAPI REST + WebSocket API, 13-table SQLAlchemy ORM, Alembic migrations, JWT/RBAC, atomic dispatch lock, transparent rule-based classifier, grounded first-aid RAG, pytest suite |
| `/web` | Premium live web platform (Victim SOS Beacon, Responder Dispatch, Admin Command Center) served directly by FastAPI at `/app` |
| `/mobile` | Flutter Android app scaffold (Material 3, signature 3-ring press-and-hold SOS beacon, `tel:112` dialer) |
| `/admin` | Flutter Web admin dashboard scaffold (Material 3, live KPIs & active incidents) |
| `/docs/first_aid` | 7 approved, versioned first-aid reference documents powering the grounded AI assistant |
| `/docs/design` | 19 Google Stitch UI mockups & The Beacon design system specification |
| `/docs/RESCUE360_SRS_Document_v1.0.docx` | Complete 17-section Software Requirements Specification |

## Quick Start (Full Live Platform)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # Generate a random JWT_SECRET_KEY
alembic upgrade head           # Creates all 13 database tables
python scripts/seed_demo.py    # Seeds demo accounts, 4 emergencies & 7 first-aid docs
uvicorn app.main:app --reload --port 8000
```

- **Live Web Platform:** `http://127.0.0.1:8000/app/`
- **Interactive Swagger API Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`

## Demo Accounts (created by `scripts/seed_demo.py`)

Password for all demo accounts is read from `DEMO_PASSWORD` (default: `RescueDemo!2026` — dev/demo only!):
- `victim@rescue360.demo` — **Victim** (SOS Beacon, Live Tracking, AI First Aid, Family Contacts)
- `responder@rescue360.demo` — **Verified Responder** (Online, Accept Rescue, Live GPS, Status Progression)
- `pending@rescue360.demo` — **Pending Responder** (blocked from dispatch until Admin verifies)
- `admin@rescue360.demo` — **Admin** (Command Center, Tactical Map, Verify Responders, Override AI Priority, Analytics, Audit Logs)

## Safety & Architectural Guarantees

1. **SOS Independence:** SOS persists immediately even if AI classification fails or is unavailable.
2. **No Silent Downgrade:** AI never automatically downgrades an emergency marked `Critical` or locked by a human.
3. **Idempotency & Concurrency:** Duplicate SOS retries reuse the original record (`idempotency_key`). Atomic conditional SQL `UPDATE` prevents two responders from accepting the same emergency (`409 Conflict`).
4. **Grounded First-Aid AI:** Retrieves strictly from `/docs/first_aid/*.md` with title, version, and section citations. Refuses to invent steps when unmatched and advises calling **112**.
5. **Emergency Calling (112):** Uses `tel:112` to open the phone dialer only; stays accessible offline.
6. **Honest Provider States:** Without live FCM/SMS credentials, family SMS alerts are recorded honestly as `skipped` in the `notifications` table.

## Running Tests

```bash
cd backend
pytest -v
```
>>>>>>> 0cfe91b (Initial commit)
