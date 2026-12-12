# Apartment Activity Hub — backend MVP

One platform for every activity, every class, every payment and every milestone in a residential community.

This repo is **Release 1 + the MVP AI features**: a local FastAPI service that replaces the
WhatsApp + spreadsheet + UPI-screenshot workflow for coaches, and gives parents a reliable view of
classes, attendance, remaining sessions and dues.

## What's in it

| Area | What works |
|---|---|
| Auth & roles | JWT login; a user can hold several roles (parent + coach); community-scoped admins |
| Family | Children with multiple guardians, family dashboard, child dashboard, attendance calendar, invoices, progress |
| Coaches | Profile with **separate** identity / qualification / background-check status, community approval, fee plans (monthly, package, per-class), progress ladders |
| Batches & classes | Batches with weekly schedule, capacity, enrollments (trial/active/paused/ended), session generation from schedule, reschedule, cancel, make-up classes |
| Attendance | Batch-wise marking in one call (`default_status: present` + exceptions), present / absent / excused, parent correction requests, audit trail |
| Billing ledger | Invoices and payments are separate; many-to-many allocations (partial payments, one payment → many invoices); only **coach-verified** payments count; receipts; duplicate UTR guard; void with guard |
| AI: UPI screenshots | Pluggable OCR (PaddleOCR / Tesseract / none) → rule-based parser (amount, UTR, date, payee, VPA, success/failed/pending) → coach match → due suggestions → **reported** payment the coach must verify |
| AI: assistants | Parent and coach natural-language queries answered from SQL-backed tools; returns `answer` + structured `data` + `source`. Optional LLM (any OpenAI-compatible endpoint) does tool-calling over the same tools |
| AI: monthly report | Per-child month report from records, template narrative, optional LLM polish that must keep the numbers |
| Notifications | In-app notifications for cancellations, attendance, invoices, payment confirmations/rejections, low package balance, level-ups, announcements |

Explicitly **not** in this release (per the MVP scope): marketplace, ads, payment gateway, automated UPI verification, real-time chat, GPS, recommendation engine, AI performance scores.

## Run it locally (step by step)

### 1. Prerequisites

* **Python 3.11 or newer.** Check with `python3 --version`.
  macOS ships 3.9, which will **not** work. Install a newer one: `brew install python@3.12`
  (or download from python.org), then use `python3.12` below.
* **git**

### 2. Get the code

```bash
git clone https://github.com/SpandanPan/apartment-activity-hub.git
cd apartment-activity-hub/backend
```

### 3. Create a virtual environment and install

```bash
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python --version                   # must say 3.11+ (3.12 recommended)
pip install -r requirements.txt
```

### 4. Create the database and load demo data

```bash
alembic upgrade head               # creates the tables (SQLite file in ../storage/)
python -m app.seed                 # demo data, dated relative to today
```

Start over any time with `python -m app.seed --reset`.

### 5. Start the server

```bash
uvicorn app.main:app --reload
```

Wait for `Uvicorn running on http://127.0.0.1:8000`, then open:

* **http://localhost:8000** — the web app (parent and coach). Pick a demo account on the first screen.
* http://localhost:8000/docs — interactive API (Swagger), for developers
* http://localhost:8000/health — quick check

### The web app (best for demos)

On the login screen, tap a demo account. No password typing needed.

| Account | What to show |
|---|---|
| **Puneet Sharma** (parent) | **Home**: classes attended, remaining, dues, next payment. **Payments → Try a sample**: AI reads a UPI screenshot, matches it to the fee and sends it to the coach (or upload a real screenshot). **Ask**: questions in plain English. **Updates**: notifications. |
| **Rahul Menon** (coach) | **Home**: students, revenue, dues, what needs attention. **Payments**: confirm the parent's payment and a receipt is issued. **Attendance**: mark everyone present, tap the exceptions, save. **Ask**: "Which parents haven't paid?", "Draft a payment reminder". |

Suggested demo path: Puneet → Payments → Try a sample → Done → switch user (top-right icon) → Rahul →
Payments → Confirm received → switch back to Puneet → Payments → View receipt.

To start the demo fresh, stop the server and run `python -m app.seed --reset`
(add `--small` for only the core families used in the tests).

Reading real screenshots needs an OCR engine: `brew install tesseract && pip install -r requirements-ocr.txt`.
Without it, use **Try a sample**.

### 6. Log in to the API page (developers)

For the API page: on `/docs`, click **Authorize** (top right), enter a username and password from the table, leave the
client fields blank, click **Authorize**, then **Close**.

### Demo logins (sample data only)

| Username | Password | Role |
|---|---|---|
| `puneet@demo.in` | `password123` | Parent (Puneet Sharma) of Aarav (football, swimming) and Diya (dance) |
| `vikram@demo.in` | `password123` | Parent of Kabir (football, part-paid) |
| `rahul@demo.in` | `password123` | Coach – Rahul Football Academy (monthly fee) |
| `priya@demo.in` | `password123` | Coach – Priya Dance Studio (12-class pack) |
| `meera@demo.in` | `password123` | Coach – Meera Swim School (pack + levels) |
| `society@demo.in` | `password123` | Community admin |
| `admin@demo.in` | `password123` | Platform admin |

These are demo accounts for a local database. Never reuse them anywhere real.

### 7. Five-minute tour

As **puneet@demo.in** (each endpoint: expand → **Try it out** → **Execute**):

1. `GET /api/v1/family/dashboard` — classes attended, remaining, dues, upcoming classes.
2. `POST /api/v1/ai/parent/query` with `{"question": "What payments are pending?"}`
   (also try "How many football classes did Aarav attend this month?").
3. `POST /api/v1/payments/evidence` — leave `file` empty and paste this into `ocr_text`:
   ```
   ₹2,000
   Paid to
   Rahul Football Academy
   Completed
   12 Dec 2026, 6:42 pm
   UPI transaction ID
   434599990777
   ```
   The response shows what was extracted, the matched invoice and a payment in status `reported`.
   Copy `payment.id`.

Then **Authorize → Logout**, log in as **rahul@demo.in**:

4. `POST /api/v1/payments/{payment_id}/verify` with `{"approve": true}` — returns a receipt number.
5. `POST /api/v1/ai/coach/query` with `{"question": "Which parents haven't paid December fees?"}`.
6. `GET /api/v1/coaches/me/dashboard`.

Log back in as Puneet and ask "What payments are pending?" again: the December fee is gone.

### Troubleshooting

| Problem | Fix |
|---|---|
| `TypeError: unsupported operand type(s) for \|` | The venv uses Python 3.9. `deactivate; rm -rf .venv` and redo step 3 with `python3.12`. |
| `{"detail":"Not authenticated"}` | Log in via **Authorize** on `/docs` first. |
| Login fails after pulling new changes | Demo users changed; run `python -m app.seed --reset`. |
| `command not found: uvicorn` | Activate the venv: `source .venv/bin/activate`. |
| zsh `event not found` | zsh treats `!` specially; quote the argument or avoid `!` in commands. |

Each new terminal needs `source .venv/bin/activate` before running anything.

### Postgres via Docker

```bash
docker compose up --build
docker compose exec api python -m app.seed
```

### Tests

```bash
cd backend && pytest -q        # 30 tests: isolation, attendance credits, ledger, OCR parser, assistants
```

## Turning on OCR and the LLM

* **OCR**: `pip install -r requirements-ocr.txt` and install the Tesseract binary, or install PaddleOCR
  (better on app screenshots). `OCR_ENGINE=auto` picks Paddle → Tesseract → none. With none, the
  upload is stored and the parent/coach enters the details; you can also post `ocr_text` directly
  (handy for testing parser changes).
* **LLM**: set `LLM_API_KEY` (and `LLM_BASE_URL`/`LLM_MODEL` for Azure, Ollama, vLLM…). The
  assistant then uses function calling over the same grounded tools. With no key, a deterministic
  intent router answers the common questions. `GET /health` shows what's active.

## Key flows (curl-free tour in Swagger)

1. **Parent uploads a screenshot** — `POST /api/v1/payments/evidence` (file or `ocr_text`).
   Response: extracted fields + confidence, warnings (failed txn, duplicate UTR, same image re-uploaded,
   unknown payee), matched coach, suggested invoice allocation, and a `reported` payment.
2. **Coach verifies** — `GET /api/v1/payments?status=reported`, view the image at
   `/payments/evidence/{id}/file`, then `POST /payments/{id}/verify` (`approve`, optional reallocation).
   Parent gets a notification and `GET /payments/{id}/receipt`.
3. **Coach marks attendance** — `POST /api/v1/classes/{id}/attendance` with
   `{"default_status": "present", "records": [{"enrollment_id": "...", "status": "absent"}]}`.
4. **Parent asks** — `POST /api/v1/ai/parent/query` `{"question": "How many football classes did Aarav attend last month?"}`.
5. **Coach asks** — `POST /api/v1/ai/coach/query` `{"question": "Which parents haven't paid December fees?"}`.

## Design rules baked into the code

* **Scheduled ≠ conducted.** Cancelled sessions never consume package credits. `absent` consumes a
  credit, `excused` does not (that's a policy knob in `services/attendance.py`).
* **A screenshot is evidence, not money.** OCR never creates a verified payment. Duplicate UTRs are
  rejected per coach; identical images are flagged.
* **Money is integer paise** in the database, decimals at the API edge.
* **The LLM never produces numbers.** Every figure comes from `ai/tools.py`; responses carry the raw
  `data` and a `source` so the UI can render tables and you can audit answers.
* **Least privilege.** Parents see only their children; coaches see only children in their batches;
  unknown or foreign IDs return 404 rather than 403.
* **Verification is explicit.** Identity, qualification and background check are three separate
  fields; approving a coach sets none of them.
* **Audit trail** for attendance edits/corrections, payment report/verify/reject/reallocate, invoices,
  enrollments and coach approvals (`audit_logs`).

## Layout

```
backend/
  app/
    main.py, config.py, seed.py
    api/        auth, admin, children(+family), coaches, batches, classes, payments, comms, ai
    models/     people, activities, billing, comms, enums
    schemas/    pydantic request/response models
    services/   attendance maths, billing ledger, audit/notify/numbering
    ai/         ocr, payment_parser, payment_matching, periods, tools, assistant, llm, report_generator
    core/       security (bcrypt/JWT), permissions (row-level checks)
  alembic/      migrations (initial schema)
  tests/
frontend/       demo web app for parents and coaches (plain HTML/JS, served by FastAPI at /)
storage/        uploaded screenshots, reports, SQLite db (git-ignored)
docs/PRODUCT_DECISIONS.md
```

## Next steps

* Production mobile apps (React Native / Flutter) on this API; the `frontend/` web app is a demo client.
* WhatsApp chat import into a review queue (Release 2).
* Scheduled jobs for due-date reminders and monthly reports.
* Pilot: one apartment, 3 coaches, 15–20 parents, 3–4 weeks; track attendance-update rate and
  payment reconciliation rate.
