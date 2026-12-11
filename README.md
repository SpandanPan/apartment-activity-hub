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

## Run it locally (SQLite, no Docker)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                                 # optional
alembic upgrade head
python -m app.seed                                      # demo data, relative to today
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs, click **Authorize**, and log in with a demo account (password `password123`):

| Email | Role |
|---|---|
| `ananya@demo.in` | parent of Aarav (football, swimming) and Diya (dance) |
| `vikram@demo.in` | parent of Kabir (football, part-paid) |
| `rahul@demo.in` | coach – Rahul Football Academy (monthly fee) |
| `priya@demo.in` | coach – Priya Dance Studio (12-class pack) |
| `meera@demo.in` | coach – Meera Swim School (pack + levels) |
| `society@demo.in` | community admin |
| `admin@demo.in` | platform admin |

Reset demo data any time: `python -m app.seed --reset`.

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
storage/        uploaded screenshots, reports, SQLite db (git-ignored)
docs/PRODUCT_DECISIONS.md
```

## Next steps

* React + TypeScript parent and coach apps against this API.
* WhatsApp chat import into a review queue (Release 2).
* Scheduled jobs for due-date reminders and monthly reports.
* Pilot: one apartment, 3 coaches, 15–20 parents, 3–4 weeks; track attendance-update rate and
  payment reconciliation rate.
