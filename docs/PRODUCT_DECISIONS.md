# Product decisions (frozen for MVP 1.0)

| Decision | Choice |
|---|---|
| First build | Backend MVP (FastAPI) – UI comes next |
| Users | Parents + coaches; minimal admin |
| Payments | Manual entry + UPI screenshot OCR, coach confirmation. No gateway |
| AI in MVP | Screenshot OCR + due matching, parent/coach assistant, monthly child report |
| Not in MVP | WhatsApp import, marketplace, ads, gateway, automated UPI verification, chat, GPS, AI scores |
| Database | SQLite locally, Postgres-ready (same models, Alembic, docker-compose) |
| Positioning | Operating system for activities in residential communities; payments are the entry point |

## Policies encoded in code (change deliberately)

* Credits consumed by: `present`, `absent`. Not consumed: `excused`, cancelled sessions.
* Remaining classes = sum of `classes_included` on non-void invoices − consumed credits. For monthly
  plans without a class cap: scheduled sessions left in the current month.
* A payment counts toward a balance only when `verified` by the coach who received it.
* A coach recording a payment they received (cash) is verified immediately; parent-reported payments
  always need the coach.
* UPI reference numbers are unique per coach among non-rejected payments.
* Invoices with live payments cannot be voided.

## Open questions for the pilot

* Should a no-show without notice (`absent`) always consume a credit? Some coaches will want discretion.
* Package validity/expiry: `fee_plans.validity_days` is stored but not enforced yet.
* Sibling discounts: model as a negative line or a discounted invoice amount?
* Will coaches pay ₹299–699/month? Validate before building billing for coaches.
