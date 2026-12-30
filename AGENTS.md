# RESCUE360 — Project Instructions (`AGENTS.md`)

**Project Name:** RESCUE360  
**Tagline:** "Every Second Matters. Every Life Counts."  
**Scope:** CSE final-year project, live demo, and portfolio-grade intelligent emergency response system.  
**Mentor Note:** The developer is a student — explain setup steps, commands, and architectural decisions in simple, clear language.

---

## How to Work

- Plan first and wait for approval before writing app code.
- Build one phase at a time. After each phase: run it, test it, show proof, list what is left, then stop.
- Never claim something works unless you ran it. Explicitly state what is mocked, stubbed, or unfinished.
- Never hardcode secrets. Use `.env` (kept out of Git) and maintain `.env.example` with placeholders only.
- Ask before deleting files, changing the stack, or using any paid service.

---

## Repository Structure

- `/mobile` — Flutter Android application (Victim & Responder roles)
- `/admin` — Flutter Web administrator dashboard
- `/backend` — Python FastAPI REST + WebSocket API, SQLAlchemy models, Alembic migrations, AI/RAG services
- `/docs` — Documentation, SRS, first-aid approved corpus (`/docs/first_aid`), and Stitch UI designs (`/docs/design`)

---

## Technology Stack

- **Android App:** Flutter, Dart, Material 3, Riverpod, Google Maps SDK, Geolocator, Firebase Cloud Messaging (FCM), Flutter Secure Storage
- **Admin Dashboard:** Flutter Web (Material 3, Riverpod)
- **Backend:** Python FastAPI, Pydantic, SQLAlchemy, Alembic, WebSockets, JWT authentication, role-based access control (RBAC)
- **Database:** PostgreSQL hosted on Neon (with proper keys, constraints, indexes, and UTC timestamps)
- **Push Notifications:** Firebase Cloud Messaging (FCM)
- **Maps & Location:** Google Maps SDK and device GPS
- **Deployment:** Render (FastAPI backend), Neon (PostgreSQL)
- **UI Design:** Google Stitch reference screens stored in `/docs/design`

---

## User Roles

1. **Victim**
   - Register/login, personal dashboard, press-and-hold SOS trigger, category selection, auto GPS capture
   - Call 112 (opens Android dialer only), AI first-aid guidance, live responder tracking
   - Trusted family contacts, emergency history, cancel false alarm with confirmation

2. **Responder**
   - Register and await admin verification
   - Online/offline availability toggle, receive nearby emergency notifications (verified responders only)
   - Accept/reject requests, navigate to victim, share live GPS location during active rescue
   - Update rescue status: `Accepted`, `En Route`, `Arrived`, `Assistance Started`, `Resolved`

3. **Admin**
   - Secure administrator login, dashboard statistics, view all active/historical emergencies
   - Manage victims and responders, verify/approve/reject/suspend responder accounts
   - Assign/reassign responders, live incident map, manage categories, audit logs, reports & analytics

---

## Safety & Architectural Rules

- **SOS Independence:** SOS must work even if AI is down or unavailable. AI must never delay emergency persistence or notification.
- **No Silent Downgrade:** AI must never automatically downgrade an emergency marked Critical by a user or authorized human.
- **Accidental Trigger & Failure Handling:** Press-and-hold interaction to send SOS. Show `sent`, `failed`, and `retry` states honestly. Support manual/no-location fallback if GPS is denied or unavailable.
- **Emergency Calling (112):** "Call 112" only opens the Android phone dialer. Never claim a call connected unless confirmed by device/user. Always use a dummy number during testing — never place a real emergency call. Keep 112 accessible even when backend or AI is down.
- **Grounded First-Aid AI:** Retrieve guidance only from approved, versioned documents in `/docs/first_aid`, and display the source reference for every recommendation. If no matching source is found, clearly state that information is unavailable and advise calling 112. Never diagnose, prescribe, or invent medical steps.
- **Location Privacy & Tracking Links:** Collect and share location only with explicit consent during an active emergency. Tracking links must use high-entropy random tokens, expire automatically, and be revocable. Stop tracking when closed, expired, or revoked.
- **Responder Eligibility:** Only admin-verified responders may receive rescue requests.
- **Security Basics:** Hash passwords with Argon2id or bcrypt; use short-lived JWT access tokens + secure refresh tokens; store mobile tokens in Flutter Secure Storage; enforce RBAC and resource-level authorization server-side; use UTC timestamps in DB and local time in clients; keep secrets out of client apps and Git; minimize sensitive data in push notifications and logs.
- **Reliability & Concurrency:** Prevent duplicate SOS creation on retry (idempotency key). Prevent two responders from accepting the same emergency (database transaction/locking check).

---

## Emergency Classification

- **Categories:** `Road Accident`, `Fire`, `Medical`, `Cardiac`, `Personal Safety`, `Natural Disaster`, `Other`
- **Priority Levels:** `Critical`, `High`, `Medium`, `Low`
- Use transparent rule-based classification with confidence scores, recorded explanations/versions, and human override/escalation. Never downgrade Critical automatically.

---

## Database Tables

All tables must include primary keys, foreign keys, constraints, indexes, and UTC timestamps:

1. `users`
2. `victim_profiles`
3. `responder_profiles`
4. `emergency_contacts`
5. `emergencies`
6. `emergency_locations`
7. `responder_assignments`
8. `responder_location_updates`
9. `notifications`
10. `emergency_status_history`
11. `ai_classifications`
12. `first_aid_sources`
13. `audit_logs`

---

## Required API Endpoints

- **Auth:** `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- **Emergencies:** `POST /emergencies/sos`, `GET /emergencies/active`, `GET /emergencies/{id}`, `PATCH /emergencies/{id}/status`, `POST /emergencies/{id}/cancel`
- **Responders:** `GET /responders/nearby`, `POST /responders/availability`, `POST /responders/accept/{emergency_id}`, `POST /responders/location`
- **Family Contacts:** `POST /family/contacts`, `GET /family/contacts`, `DELETE /family/contacts/{id}`
- **AI:** `POST /ai/classify`, `POST /ai/first-aid`
- **WebSocket:** `/ws/tracking/{emergency_id}` (authenticated, role/resource authorized)

*(Additional endpoints such as token refresh, admin responder verification/assignment, audit logs, analytics, and health checks will be added in their respective phases.)*

---

## Design System ("The Beacon")

Calm, premium, high-contrast Material 3 aesthetic. Avoid clutter, excessive gradients, and unnecessary animations.

- **Background:** `#07142B` (Deep Navy)
- **Cards / Surfaces:** `#10233F`
- **Primary Text:** `#F7F9FC`
- **Emergency Accent (emergencies only):** `#FF3B47`
- **Safe / Resolved Accent:** `#27D3B5`
- **Warning Accent:** `#FFB547`
- **Headings Font:** `Barlow Semi Condensed`
- **Body Font:** `Atkinson Hyperlegible`
- **Signature Component:** Red beacon SOS button with three concentric rings
- **Accessibility:** Minimum `48dp` touch targets; status communicated via text + icons (not color alone); include loading, empty, offline, and error states.
- **Design Reference:** Match Google Stitch screens stored in `/docs/design` when present.

---

## Development Phases

1. Setup, database, migrations, auth, roles
2. SOS end to end: hold, GPS, save, show on admin
3. Responder accept and live tracking
4. Notifications and family alerts
5. Classification and first-aid assistant
6. Admin analytics and audit logs
7. Polish, tests, deployment, README, demo script

## Definition of Done

Two Android phones can complete the full workflow — SOS trigger, responder accept, live tracking, and resolution — and the Flutter Web admin dashboard sees every step in real time.
