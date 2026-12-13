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

## Screens

Taken from the demo data at iPhone size (`python -m app.seed --reset`). Tap any image to see it full size.

### Sign in (mobile number + OTP)

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/01-welcome.jpg"><img src="docs/screenshots/01-welcome.jpg" width="200" alt="Welcome: choose parent or coach"></a><br><sub>Welcome: choose parent or coach</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/02-sign-in-mobile.jpg"><img src="docs/screenshots/02-sign-in-mobile.jpg" width="200" alt="Sign in with mobile number"></a><br><sub>Sign in with mobile number</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/03-otp.jpg"><img src="docs/screenshots/03-otp.jpg" width="200" alt="Enter the OTP (demo shows the code)"></a><br><sub>Enter the OTP (demo shows the code)</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/04-sign-up.jpg"><img src="docs/screenshots/04-sign-up.jpg" width="200" alt="New parent: city, society, name"></a><br><sub>New parent: city, society, name</sub></td></tr>
</table>

### Parent

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/10-parent-home.jpg"><img src="docs/screenshots/10-parent-home.jpg" width="200" alt="Parent home: per-child summary and next fee"></a><br><sub>Parent home: per-child summary and next fee</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/11-parent-home-child.jpg"><img src="docs/screenshots/11-parent-home-child.jpg" width="200" alt="Home filtered to one child"></a><br><sub>Home filtered to one child</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/12-parent-classes.jpg"><img src="docs/screenshots/12-parent-classes.jpg" width="200" alt="Classes in the society: timing, fee, rating"></a><br><sub>Classes in the society: timing, fee, rating</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/13-parent-payments.jpg"><img src="docs/screenshots/13-parent-payments.jpg" width="200" alt="Payments: dues, Pay by UPI, upload proof"></a><br><sub>Payments: dues, Pay by UPI, upload proof</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/14-parent-pay-upi.jpg"><img src="docs/screenshots/14-parent-pay-upi.jpg" width="200" alt="Pay by UPI (QR on a laptop)"></a><br><sub>Pay by UPI (QR on a laptop)</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/15-parent-screenshot-read.jpg"><img src="docs/screenshots/15-parent-screenshot-read.jpg" width="200" alt="AI reads the payment screenshot"></a><br><sub>AI reads the payment screenshot</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/16-parent-wont-attend.jpg"><img src="docs/screenshots/16-parent-wont-attend.jpg" width="200" alt="Tell the coach: won't attend today"></a><br><sub>Tell the coach: won't attend today</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/17-parent-schedule.jpg"><img src="docs/screenshots/17-parent-schedule.jpg" width="200" alt="Schedule with the absence noted"></a><br><sub>Schedule with the absence noted</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/18-parent-ask.jpg"><img src="docs/screenshots/18-parent-ask.jpg" width="200" alt="Ask the assistant"></a><br><sub>Ask the assistant</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/19-parent-updates.jpg"><img src="docs/screenshots/19-parent-updates.jpg" width="200" alt="Updates: announcements, receipts, reminders"></a><br><sub>Updates: announcements, receipts, reminders</sub></td></tr>
</table>

### Child profile

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/20-child-attendance.jpg"><img src="docs/screenshots/20-child-attendance.jpg" width="200" alt="Child: attendance history"></a><br><sub>Child: attendance history</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/21-child-progress.jpg"><img src="docs/screenshots/21-child-progress.jpg" width="200" alt="Child: level and skills"></a><br><sub>Child: level and skills</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/22-child-monthly-summary.jpg"><img src="docs/screenshots/22-child-monthly-summary.jpg" width="200" alt="Child: AI monthly summary"></a><br><sub>Child: AI monthly summary</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/23-parent-profile.jpg"><img src="docs/screenshots/23-parent-profile.jpg" width="200" alt="Profile: children, guardians, societies"></a><br><sub>Profile: children, guardians, societies</sub></td></tr>
</table>

### Settings, help, dark mode and languages

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/24-settings.jpg"><img src="docs/screenshots/24-settings.jpg" width="200" alt="Settings: WhatsApp, language, theme, help"></a><br><sub>Settings: WhatsApp, language, theme, help</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/25-help-faq.jpg"><img src="docs/screenshots/25-help-faq.jpg" width="200" alt="Help & FAQ with email support"></a><br><sub>Help & FAQ with email support</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/26-dark-mode.jpg"><img src="docs/screenshots/26-dark-mode.jpg" width="200" alt="Dark mode"></a><br><sub>Dark mode</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/27-hindi.jpg"><img src="docs/screenshots/27-hindi.jpg" width="200" alt="Hindi"></a><br><sub>Hindi</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/28-kannada.jpg"><img src="docs/screenshots/28-kannada.jpg" width="200" alt="Kannada"></a><br><sub>Kannada</sub></td></tr>
</table>

### Coach

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/30-coach-pending.jpg"><img src="docs/screenshots/30-coach-pending.jpg" width="200" alt="New coach waiting for approval"></a><br><sub>New coach waiting for approval</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/31-coach-home.jpg"><img src="docs/screenshots/31-coach-home.jpg" width="200" alt="Coach home: today's classes, money to confirm"></a><br><sub>Coach home: today's classes, money to confirm</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/32-coach-batches.jpg"><img src="docs/screenshots/32-coach-batches.jpg" width="200" alt="Batches across societies"></a><br><sub>Batches across societies</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/33-coach-batch.jpg"><img src="docs/screenshots/33-coach-batch.jpg" width="200" alt="Batch: students, contacts, schedule"></a><br><sub>Batch: students, contacts, schedule</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/34-coach-invite.jpg"><img src="docs/screenshots/34-coach-invite.jpg" width="200" alt="Invite parents with a WhatsApp link"></a><br><sub>Invite parents with a WhatsApp link</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/35-coach-new-batch.jpg"><img src="docs/screenshots/35-coach-new-batch.jpg" width="200" alt="Create a batch"></a><br><sub>Create a batch</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/36-coach-attendance.jpg"><img src="docs/screenshots/36-coach-attendance.jpg" width="200" alt="One-tap attendance"></a><br><sub>One-tap attendance</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/37-coach-payments.jpg"><img src="docs/screenshots/37-coach-payments.jpg" width="200" alt="Confirm payments; remind unpaid"></a><br><sub>Confirm payments; remind unpaid</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/38-coach-reports.jpg"><img src="docs/screenshots/38-coach-reports.jpg" width="200" alt="Reports: money and attendance"></a><br><sub>Reports: money and attendance</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/39-coach-profile.jpg"><img src="docs/screenshots/39-coach-profile.jpg" width="200" alt="Coach profile, UPI ID, verification"></a><br><sub>Coach profile, UPI ID, verification</sub></td></tr>
</table>

### Society admin

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/40-admin-home.jpg"><img src="docs/screenshots/40-admin-home.jpg" width="200" alt="Society admin: overview"></a><br><sub>Society admin: overview</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/41-admin-coaches.jpg"><img src="docs/screenshots/41-admin-coaches.jpg" width="200" alt="Coaches in the society"></a><br><sub>Coaches in the society</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/42-admin-approve.jpg"><img src="docs/screenshots/42-admin-approve.jpg" width="200" alt="Verify and approve a coach"></a><br><sub>Verify and approve a coach</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/43-admin-residents.jpg"><img src="docs/screenshots/43-admin-residents.jpg" width="200" alt="Residents"></a><br><sub>Residents</sub></td></tr>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/44-admin-activities.jpg"><img src="docs/screenshots/44-admin-activities.jpg" width="200" alt="Activities in the society"></a><br><sub>Activities in the society</sub></td><td align="center" valign="top" width="25%"><a href="docs/screenshots/45-admin-whatsapp.jpg"><img src="docs/screenshots/45-admin-whatsapp.jpg" width="200" alt="WhatsApp reminders outbox"></a><br><sub>WhatsApp reminders outbox</sub></td></tr>
</table>

### Invite link

<table>
<tr><td align="center" valign="top" width="25%"><a href="docs/screenshots/46-invite-join.jpg"><img src="docs/screenshots/46-invite-join.jpg" width="200" alt="What a parent sees from the invite link"></a><br><sub>What a parent sees from the invite link</sub></td></tr>
</table>

## Who does what

| Role | Responsibilities |
|---|---|
| **Platform team** (`admin@demo.in`) | Create cities and societies, onboard each society's admin |
| **Society admin** (`society@demo.in`) | Approve coaches and record ID / qualification / background checks separately, add residents and assign roles, associate existing coaches with the society, manage the activity list |
| **Coach / trainer** | Own profile, batches, fees and packages, class schedule, students (invite parents by mobile), attendance, cancellations, announcements, payment confirmation |
| **Parent** | Family profile, children, find classes and book trials, payments, rate their child's coaches |

## MVP feature checklist (where to find it in the web app)

**Parent**: register/login (role picker → Parent) · family profile (avatar, top right) · add children (Home → Add child) ·
enrolled activities (Home) · class schedule (Home → Full schedule, cancellations shown) · attendance history and
corrections (activity card → History) · remaining classes (Home) · payment history and pending payments (Payments) ·
upload payment screenshot (Payments) · coach announcements (Home, Updates) · ask AI (Ask) · monthly AI summary
(History → Monthly summary) · coach phone with Call / WhatsApp (activity cards, Find classes) · rate coaches 1–5
(only parents whose child attends that coach) · browse all activities with timings and fees (Classes).

**Coach**: register/login · coach profile with UPI details and verification status (avatar) · create activity and
batches, fees and packages (Batches → New batch) · add students and parents (batch → Add student) · class schedule,
extra / make-up classes, cancel with reason (batch → Upcoming classes) · mark attendance (Attendance) · pending
payments and unpaid fees with WhatsApp reminders (Payments) · verify payment screenshots (Payments) · send
announcements (Home or batch) · revenue and attendance reports (Home → Reports) · parent phone numbers (batch
student list) · societies in any city (Batches → Societies) · AI assistant (Ask).

**Society admin** (role picker → "Society admin? Sign in here"): society overview · approve or reject coaches with
separate verification checks (Coaches) · add residents or coaches by mobile/email and assign roles (Residents,
Coaches) · manage activities (Activities). Platform admin can also add societies.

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

The first screen asks **"I'm a parent"** or **"I'm a coach / trainer"**. Then sign in, create an
account, or tap a demo account (no password typing needed).

**Parents** (demo: Puneet Sharma)

* **Sign up**: choose your **city** (Bengaluru, Pune, Hyderabad), then **your society** from that city, plus name, mobile and email. If a coach already added your child,
  sign up with the same mobile or email and the child is already there.
* **Home**: your children (tap to filter, **+ Add child**), classes attended and remaining, dues,
  next payment, upcoming classes and coach announcements. The society name at the top switches society.
* **Classes**: browse classes in your society by activity, see days, ages, fee and seats left, and
  **Book a free trial** for a child. Join nearby societies to see their classes too.
* **Payments**: **Try a sample** (or upload a real UPI screenshot). AI reads it, matches the fee
  and sends it to the coach. Receipts once confirmed.
* **Ask** and **Updates**: plain-English questions and notifications.

**Coaches / trainers** (demo: Rahul Menon, Meera Rao, Sneha Kapoor)

* **Sign up**: choose **city**, then the **society** where you'll run classes, plus your academy name; the society admin approves you.
* **Batches → Societies**: request to run classes in more societies (any city). Each society's admin approves it.
* **Batches**: **New batch** (society, activity, days, timings, ages, capacity, monthly fee or class
  pack; the next 4 weeks of classes are scheduled automatically). Open a batch to **Add student**
  by the parent's mobile or email, **Approve** trial requests, and **Request fee**.
* **Attendance**: mark everyone present, tap the exceptions, save. **Payments**: confirm or reject
  parent payments. **Ask**: "Which parents haven't paid?", "Draft a payment reminder".

Suggested investor demo (5 minutes):

1. Parent → Puneet → Home → Payments → **Try a sample** → Done.
2. Sign out (top-right icon) → Coach → Rahul → Payments → **Confirm received** → Batches →
   **New batch** → open it → **Add student**.
3. Sign out → Parent → **Create an account** in Brigade Meadows → **Add child** → Classes →
   **Book a free trial** for the Chess class.
4. Sign out → Coach → Sneha → Batches → open Chess → **Approve**.

Cities and societies in the demo: **Bengaluru** (Prestige Lakeside, Brigade Meadows, Sobha Dream Acres), **Pune** (Amanora Park Town, Magarpatta City, Kumar Primus), **Hyderabad** (My Home Avatar, Aparna Sarovar, Lodha Meridian). Classes are seeded in the Bengaluru societies.

To start the demo fresh, stop the server and run `python -m app.seed --reset`
(add `--small` for only the core families used in the tests).

Reading real screenshots needs an OCR engine: `brew install tesseract && pip install -r requirements-ocr.txt`.
Without it, use **Try a sample**.

### After pulling new changes

```bash
cd backend && source .venv/bin/activate
pip install -r requirements.txt     # new: segno (UPI QR codes)
alembic upgrade head                # new tables: WhatsApp outbox, invite codes
python -m app.seed --reset          # fresh demo data
```

### Newer features to show

| Feature | Where | How it works |
|---|---|---|
| **Pay by UPI** | Parent → Home or Payments → *Pay by UPI* | Opens GPay / PhonePe / Paytm with the amount and the coach's UPI ID filled in; on a laptop it shows a QR code. The coach still confirms receipt. |
| **"Aarav won't attend today"** | Parent → Home → *Full schedule* → *Won't attend* | Pick a reason; the coach is told in the app and on WhatsApp. The class isn't counted against the package; *Undo* reverses it. Coach attendance shows *Parent informed*. |
| **Coach invite link** | Coach → Batches → a batch → *Invite parents* | Share the link in the class WhatsApp group. Parents tap it, sign up and are enrolled directly. |
| **WhatsApp reminders** | Parent/coach Profile (on/off) · Admin Home → *WhatsApp reminders* → *Run now* | Every 15 minutes: class in the next 2 hours, fee due tomorrow, 3 days overdue, cancellations, announcements. Each one is sent once. |
| **Hindi and ಕನ್ನಡ** | Login screen, Profile, Admin Home → *Language* | The app's labels switch language. Names, AI answers and data stay as entered. |
| **Dark mode** | Login screen (◐) or Profile → *Appearance* | Remembered on that phone. |
| **Help & FAQ** | **?** in the header, or Profile → *Help & FAQ* | Searchable questions for parents, coaches and admins. *Email us* opens an email to support with the user's account details filled in. |

### WhatsApp: demo vs real sending

By default `WHATSAPP_PROVIDER=log`: messages are only stored and shown in the admin's outbox, nothing is sent.
To send for real you need a Meta WhatsApp Business (Cloud API) account with approved message templates, then in `backend/.env`:

```
WHATSAPP_PROVIDER=meta
WHATSAPP_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
REMINDER_INTERVAL_MINUTES=15      # 0 turns the background sweep off
```

### Sending OTPs for real

Demo mode shows the code on screen. For real users, set `OTP_PROVIDER=whatsapp` with the WhatsApp settings above
and an approved *authentication* template named `login_code`. An SMS provider such as MSG91 is the usual alternative;
SMS in India needs DLT registration first.

### Support email

Set `SUPPORT_EMAIL=you@yourdomain.com` in `backend/.env`. The *Email us* button on the Help page uses it (default `support@example.com`).

### Install it on a phone (no App Store)

The web app is installable (a "PWA"): it gets a home-screen icon and opens full screen without a browser bar.

1. Put it on an **HTTPS** address. For a demo, run the server and expose it with a tunnel, e.g.
   `cloudflared tunnel --url http://localhost:8000` or `ngrok http 8000`. For longer use, deploy to Render, Railway or a small VM.
2. On the iPhone, open that address in **Safari** → *Share* → **Add to Home Screen**.
3. On Android, open it in Chrome → menu → **Install app**.

A real `.ipa` needs an Apple Developer account (US$99/year) for TestFlight; a free Xcode build stops working after 7 days.

### 6. Log in to the API page (developers)

For the API page: on `/docs`, click **Authorize** (top right), enter a username and password from the table, leave the
client fields blank, click **Authorize**, then **Close**.

### Demo logins (sample data only)

The app signs people in with their **mobile number and a 6-digit OTP**. No password is needed, and new people
sign up the same way. In demo mode (`OTP_PROVIDER=log`, the default) nothing is sent: the code appears on
screen, so tap it to fill it in. Demo people (the cards under the number box) still sign in with one tap.

*Use email and password instead* on the sign-in screen still works for the demo accounts (password `password123`).

| Mobile | Email (password `password123`) | Who |
|---|---|---|
| `9800000010` | `puneet@demo.in` | Parent (Puneet Sharma) of Aarav (football, swimming) and Diya (dance) |
| `9800000011` | `vikram@demo.in` | Parent of Kabir (football, part-paid) |
| `9800000001` | `rahul@demo.in` | Coach – Rahul Football Academy (monthly fee) |
| `9800000002` | `priya@demo.in` | Coach – Priya Dance Studio (12-class pack) |
| `9800000003` | `meera@demo.in` | Coach – Meera Swim School (pack + levels) |
| `9800000004` | `sneha@demo.in` | Coach – Sneha's Art & Chess Club (Brigade Meadows + Prestige Lakeside) |
| `9800000020` | `society@demo.in` | Society admin (Prestige Lakeside) – sign in via "Society admin? Sign in here" |
| `9800000021` | `admin@demo.in` | Platform admin (all societies; can add societies) |

To try a brand-new sign-up, use any other 10-digit number starting with 6–9.
Codes last 5 minutes, allow 5 wrong tries, and a number can request 3 codes per 10 minutes.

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
| Old screens after updating the app | The installed app caches files: reload the page (pull down on the phone) once. |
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
