# 06 — Payment and Appointment Lifecycle Assessment

**Status key:** CONFIRMED (current source), PARTIALLY VERIFIED, NOT VERIFIED, NOT IMPLEMENTED, PROPOSED.
**Scope:** read-only. No gateway, provider, schema or workflow changes were made.

---

## 1. Current payment lifecycle (CONFIRMED)

| Stage | Implementation | Evidence |
|---|---|---|
| Invoice at booking | `_create_invoice(db, clinic, appointment, service, amount_minor, currency)` creates one invoice + one invoice item; status `paid` iff amount 0 else `unpaid`; called from `create_booking` and `create_walk_in` | `backend/app/services/booking.py:123-152,387-389,754`; `models/billing.py:25-59` |
| Initiation | `POST /clinics/{clinic_id}/invoices/{invoice_id}/payments` → `add_payment`; `PaymentCreate` requires `amount_minor>0`, method in cash/upi/card/other | `api/v1/billing.py:73-141`; `schemas/billing.py:54-60` |
| Recording | `record_payment`: locks invoice (`_load_invoice(for_update=True)`), checks eligibility (completed appointment only), balance, creates `Payment(status=succeeded, currency=invoice.currency, receipt_number=RCPT…)`, recalculates invoice, sends receipt/notice, audits; no commit | `services/billing.py:40-51,105-122,309-400` |
| Idempotency | `clinic:{id}` scope, `payment:{sha256(invoice_id:caller_key)}`, request hash, reserve/replay/mismatch/in-progress, complete before single commit | `api/v1/billing.py:81-140`; `services/idempotency.py:54-79,125-202`; `billing.py:90-102` |
| Totals/status | `invoice_totals` sums payments/refunds; `recalculate_invoice` derives paid/partial/refunded/unpaid; caveat: `net>0` is labelled `partial` even when refunded | `services/serializers.py:18-25`; `billing.py:279-297` |
| Receipt | `receipt_out`/`get_receipt_for_context`, patient/doctor own visibility, unique receipt number | `billing.py:125-214`; `api/v1/billing.py:144-150`; `schemas/billing.py:85-115` |
| Cash | Only a `PaymentMethod` enum value; no cash drawer/confirmation; same immediate `succeeded` path | `enums.py:99-104`; `billing.py:352`; `frontend/components/PaymentModal.tsx:185-187` |
| Refunds | `POST /payments/{id}/refunds` → `refund_payment`: no idempotency key, no `FOR UPDATE`, creates `Refund(status=completed)` if within remaining balance, commits | `api/v1/billing.py:153-166`; `services/billing.py:402-472`; `models/billing.py:128-157` |
| Gateway/callbacks | **None** — no webhook/callback/verification route or code in `backend/app` | router enumeration `api/router.py:18-30`, `main.py:12,184`; billing routes listed above |

**CONFIRMED:** browser success is not proof of payment. A 200/toast/receipt only proves a local `Payment` row was written by staff. There is no pending→captured state (`PaymentStatus` only `succeeded/partially_refunded/refunded`, `enums.py:106-109`).

**Stale evidence warning:** `docs/billing/PAYMENTS_REFUNDS_ANALYTICS_REVIEW.md:9-10,24-25` says "no payment idempotency" — current source **does** have payment idempotency; the statement remains true for refunds.

## 2. Confirmed risks (payment)

| ID | Priority | Finding | Impact |
|---|---|---|---|
| PAY-01 | P1 | Refunds have no idempotency key, no row lock, no DB dedupe (`billing.py:412-450`; `models/billing.py:128-137`) | Concurrent/duplicate refunds can exceed the original payment; stale payment status and double-counted totals |
| PAY-02 | P1 | No server-side payment verification/gateway callback; all methods auto-`succeeded` (`billing.py:352`) | Local records can claim payment without money movement; no future callback dedupe primitive |
| PAY-03 | P2 | Cash has no two-step authorization or attestation (`billing.py:352`) | Single actor can mark cash collected without oversight |
| PAY-04 | P2 | Cancellation voids unpaid/partial invoices only; paid/refunded payments remain under void invoice, no reversal (`booking.py:560-564`) | Financial records may look contradictory |
| PAY-05 | P3 | Refund has no currency field; currency is server-derived for payments (`billing.py:350`) | No mismatch risk today, but no explicit `invoice.currency == clinic.currency` check |

## 3. Proposed payment state machine and controls (PROPOSED only)

1. Introduce explicit states `pending → succeeded → partially_refunded → refunded` (and optional `failed/voided`) instead of unconditional `succeeded` at creation; all transitions through one function that locks the payment/invoice row and validates `(action, from_state)`, with one audit row per change.
2. Apply the existing idempotency framework to refunds: scope `clinic:{id}`, key `refund:{sha256(payment_id:caller_key)}`, hash `payment_id+amount+reason`; replay cached response; add a DB-level unique request/event id to survive non-HTTP retries.
3. Re-check `refundable` **under `FOR UPDATE`**; write `Refund` as `pending → completed`; keep `amount > 0` and `<= balance` server-side.
4. Future gateway callbacks (not now): verify provider HMAC, persist provider event id uniquely before mutation, treat browser redirects as non-authoritative, reconcile before `succeeded`.
5. Keep amounts in integer minor units and derive currency server-side; require `payment.currency == invoice.currency == clinic.currency`.
6. Authorized cash confirmation: two-step desk tender (`pending` → `succeeded`) with `recorded_by`, timestamp/attestation, optional second admin authorization; receipt number issued only after confirmation. Reuse `IdempotencyKey`, `write_audit`, `next_reference`, RLS/roles. No new gateway or paid service.

## 4. Appointment lifecycle (CONFIRMED)

| Transition | From → To | Roles | Source |
|---|---|---|---|
| booking | none → confirmed | public/staff (source differs) | `booking.py:361`; `public.py:187-198` |
| walk-in | none → checked_in | staff | `booking.py:738-755` |
| check_in | confirmed → checked_in | admin, receptionist | `booking.py:603-607` |
| start | checked_in → in_progress | admin, receptionist, doctor | `booking.py:608-612` |
| complete | in_progress → completed | **admin, doctor (receptionist excluded)** | `booking.py:613-617` |
| no_show | confirmed/checked_in → no_show | admin, receptionist, doctor | `booking.py:618-622` |
| cancel | confirmed/checked_in → cancelled | role rules in `cancel_appointment` | `booking.py:523-583` |
| reschedule | confirmed → confirmed (+time/branch) | `booking.py:451-464` | `booking.py:442-520` |
| queue call/start/done/skip | queue status changes; side effects on appointment | admin, receptionist, doctor for **all** queue actions | `services/queue.py:23-28,94-104,130-168` |

**CONFIRMED divergence:** `change_status('complete')` excludes receptionist (`booking.py:616`), but queue `done` allows receptionist (`queue.py:94-99`) and sets appointment `completed` (`queue.py:143-154`). Frontend mirrors: `Appointments.tsx:732` hides Complete for receptionists, but `Queue.tsx:225-252` renders "Complete visit" by queue status only and `/app/queue` is reachable by receptionists (`App.tsx:70-75`). Since payment requires `completed` (`billing.py:115-120`), receptionists can enable billing through the queue path.

**No central validator:** two independent transition tables plus ad-hoc checks in cancel/reschedule; queue actions write appointment status directly. No `FOR UPDATE` on appointment in any transition path (`booking.py:77-87`, `queue.py:77-88`), so concurrent transitions can both pass guards and write duplicate history/audit rows. `change_status start` does not set `started_at` while queue `start` does (`booking.py:653-655` vs `queue.py:131`).

## 5. Proposed unified lifecycle (PROPOSED only)

1. One declarative transition registry `(from_status, action) → (to_status, required_roles, side_effects)` and one `transition_appointment()`; queue actions delegate to it; queue status derived/synchronised atomically including timestamps.
2. Explicit role decision for `complete`: either admin/doctor only (receptionist mapped to a non-clinical "ready for sign-off") or documented as allowed for receptionists everywhere.
3. `SELECT … FOR UPDATE` the appointment; idempotent replay via `(appointment_id, action, idempotency_key)`; "already in target state" = no-op success; at most one history + one audit row per real change.
4. Consistent audit action naming and actor/reason; no automatic cancellation; cancellation remains explicit, with invoice voiding paired to an authorized refund flow.
5. Frontend: replace local booleans (`Appointments.tsx:728-737`, `Queue.tsx:225-252`) with a server-provided `allowed_actions` capability list; keep `RequireRole` as coarse gating only.

No implementation performed.
