# ClinicFlow — Tester 1 Receptionist & Clinic Operations Manual Test Programme

**Milestone:** M5 client-showcase acceptance
**Mode:** Human-in-the-loop. The QA coordinator prepares steps/expected results; **Tester 1 performs every action**.
**Results rule:** `Actual` is `PENDING` until the tester performs the action and reports it. No result is inferred from code or prior automated runs.
**Code rule:** No application changes during testing. Only this test artefact may be edited.

## Environment (prepared by QA coordinator)
- Frontend: `http://localhost:5175` (ClinicFlow, demo config). Backend: `http://127.0.0.1:8010` → disposable DB `127.0.0.1:55432/clinicflow_rls_test`.
- Demo credentials (login page quick-fill buttons): `reception@sunrise.demo`, `owner@sunrise.demo`, `dr.rao@sunrise.demo`, `patient@sunrise.demo`, `platform@clinicflow.dev`. Password for all: `DemoPass123!`.
- Two clinics are seeded: **Sunrise Family Clinic** (INR) and **Lakeside Multispecialty** (AED).
- Screenshot IDs: `SHOT-Rnn`. Defect IDs: `DEF-nnn` (severity, steps, actual vs expected, screenshot reference).

## Results legend
- Actual: `PENDING` | `PASS` | `FAIL` | `BLOCKED`
- Every case below has: **Steps**, **Expected**, **Actual (PENDING)**, **Screenshot**, **Defect**.

---

### A. Login and logout

**R-01 — Receptionist login (happy path)**
- Steps: Open `/login` → click **Receptionist** quick-fill → verify email/password populated → click **Sign in**.
- Expected: Redirect to `/app`; header shows "Sunrise Family Clinic / Receptionist / Neha Verma"; dashboard loads with today's metrics; no console errors.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-02 — Invalid credentials**
- Steps: Sign out (or use a fresh session) → enter `reception@sunrise.demo` + `WrongPassword123!` → **Sign in**.
- Expected: Inline error message; no redirect; no partial session; no token/cookie set.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-03 — Logout and session termination**
- Steps: Click avatar `NV` (top-right) → **Log out** → press browser Back.
- Expected: Return to public/login; protected routes inaccessible; Back does not display stale clinic data.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### B. Dashboard

**R-04 — Dashboard metrics (reception)**
- Steps: On `/app` as reception, inspect "Today's appointments", waiting/in-consult, collected/outstanding, schedule list.
- Expected: Counts match the appointment diary and queue; currency INR; no placeholder zeros when data exists.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-05 — Dashboard navigation links**
- Steps: Click each nav item: Appointments, Availability, Live queue, Patients, Payments, Reports, Notifications.
- Expected: Each opens the correct route; active item highlighted; no 404; role-inappropriate items absent.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-06 — Role restriction: Settings**
- Steps: As reception, try `/app/settings` directly in the address bar.
- Expected: Access denied / redirect; no admin controls rendered.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### C. Patient lookup

**R-07 — Search by name**
- Steps: Patients → type `Rohan` in search → inspect results.
- Expected: Matching patient(s) with patient number, phone, email; no other clinics' patients.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-08 — Search by phone / patient number**
- Steps: Search `+919800000011`, then `P-0002`.
- Expected: Correct patient returned for each; stable ordering.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-09 — Empty and boundary search**
- Steps: Search `zzzzzz`, then a single character `R`.
- Expected: Empty state with clear message for no matches; no console errors; no unbounded result set for single character.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### D. New appointments

**R-10 — Create scheduled appointment**
- Steps: Appointments → **New appointment** → Scheduled visit → choose doctor + service → pick slot → Existing patient search → select patient → **Create appointment**.
- Expected: 201-style success toast; appointment appears in diary; status `confirmed`; invoice created `unpaid`; reference shown.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-11 — Missing patient selection (negative)**
- Steps: Repeat R-10 but submit without selecting a patient.
- Expected: Validation message "Select a patient from the search results."; no appointment created.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-12 — Duplicate booking / conflict**
- Steps: Submit the same booking twice quickly (double-click **Create appointment**), then attempt a second booking in the same slot with a different idempotency key.
- Expected: No duplicate appointment; second attempt rejected as slot unavailable; confirmation appears once.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-13 — Boundary date range**
- Steps: In slot picker, inspect today, +1 day, +60 days, +61 days if reachable.
- Expected: No past slots; no slots beyond configured `max_advance_days`; clear empty-day message.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### E. Walk-in appointments

**R-14 — Create walk-in**
- Steps: New appointment → **Walk-in** → doctor + service → select existing patient → **Add walk-in to queue**.
- Expected: Appointment created with status `checked_in`; queue entry appears immediately with token; invoice `unpaid`.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-15 — Walk-in duplicate submission**
- Steps: Double-click **Add walk-in to queue**.
- Expected: Exactly one appointment and one queue token; button disabled while pending.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-16 — Walk-in in diary**
- Steps: Return to Appointments (Today) → locate the new walk-in.
- Expected: Row shows Walk-in source, `checked_in`, unpaid balance = service fee.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### F. Public booking visibility

**R-17 — Public directory (anonymous)**
- Steps: Log out → open `/` → inspect clinic cards.
- Expected: Both Sunrise and Lakeside listed with location, doctors/services count; no login required.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-18 — Public profile and booking**
- Steps: Open `/c/sunrise` → select service → doctor → day → slot → enter name/phone/email → **Confirm appointment**.
- Expected: Confirmation page with booking reference, doctor, date/time, fee; "pay at clinic" wording.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-19 — Reception sees public booking**
- Steps: Log in as reception → Appointments → Tomorrow/date filter → find reference from R-18.
- Expected: Booking visible with source `Online`, status `confirmed`, unpaid invoice, correct patient details.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### G. Appointment diary and search

**R-20 — Diary filters**
- Steps: Appointments → Today / Tomorrow; filter by doctor, by status; inspect table.
- Expected: Correct subsets; columns TIME/PATIENT/DOCTOR/SERVICE/STATUS/PAYMENT/SOURCE readable; no overflow.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-21 — Appointment search**
- Steps: Use search box with a reference, patient name, and phone.
- Expected: Correct row(s) returned; no results from other clinics.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-22 — Empty filter state**
- Steps: Filter to a doctor/status combination with no visits.
- Expected: Empty state message, no stale rows, reload clears filters predictably.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### H. Rescheduling and cancellation

**R-23 — Authorized reschedule**
- Steps: Open a `confirmed` appointment drawer → note original time → **Reschedule** → pick an available slot → confirm.
- Expected: Start time changes; `rescheduled_count` increments; history records old→new; patient/staff notifications created; no double-booking.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-24 — Reschedule boundary**
- Steps: Try to reschedule a `completed`/`cancelled` appointment, and try an occupied slot.
- Expected: Rejected with clear conflict/state message; original booking unchanged.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-25 — Cancel appointment**
- Steps: Drawer → **Cancel** → provide reason → confirm.
- Expected: Status `cancelled`; invoice `void`; history preserved; no payment accepted afterwards.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-26 — Duplicate cancel**
- Steps: Click **Cancel** again / double-click confirm.
- Expected: Rejected (`409`-style message); no duplicate history entries.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### I. Check-in and queue

**R-27 — Check-in**
- Steps: Open a `confirmed` appointment → **Check in**.
- Expected: Status `checked_in`; queue entry created with sequential token; "in at" timestamp.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-28 — Duplicate check-in**
- Steps: Click **Check in** again.
- Expected: Rejected; no second queue token.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-29 — Queue visibility**
- Steps: Live queue → inspect Waiting/Called/In consult/Completed columns and counters.
- Expected: Tokens ordered; counters equal visible cards; 20s-style refresh does not duplicate cards.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### J. Start and complete visit

**R-30 — Call → Start**
- Steps: Waiting card → **Call** → **Start** (or Start directly).
- Expected: Status progresses `called` → `in_progress`; appointment status `in_progress`; queue column updates.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-31 — Complete visit**
- Steps: In-consult card → **Complete visit**.
- Expected: Queue status `done`; appointment status `completed`; visit timeline updated; invoice still `unpaid`.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-32 — Invalid progression**
- Steps: Try **Start** on a done/skipped entry; try **Complete visit** twice.
- Expected: Rejected with conflict; no repeated history or status corruption.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### K. Doctor delay / emergency / coordination

**R-33 — Doctor announces 30-min delay**
- Steps: Log in as doctor → Availability → **Announce delay** → 30 min → confirm.
- Expected: Status `delayed`; affected appointments listed with original vs estimated time; patient notifications created; **appointments unchanged**.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-34 — Invalid delay duration**
- Steps: Try custom 7 min, 600 min, 0, negative.
- Expected: Validation errors; no exception created.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-35 — Emergency unavailability (unknown return)**
- Steps: Availability → **Unavailable** → tick "Return time unknown" → confirm.
- Expected: Status `temporarily_unavailable`; affected visits flagged; no auto-cancel/reschedule; neutral patient wording.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-36 — Restore availability**
- Steps: Availability → **Restore**.
- Expected: Status `available`; exception history shows resolved entry; previously approved reschedules not undone.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-37 — Reception coordination**
- Steps: As reception → Availability → affected appointment → **Contacted** → **Rescheduled** → **Done**.
- Expected: Coordination status updates; original vs estimated vs actual rescheduled times distinguishable; no automatic changes.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-38 — Other doctor's availability denied**
- Steps: As doctor, attempt to set another doctor's status (API/UI where exposed).
- Expected: Denied with generic 404; no data leaked.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### L. Payments

**R-39 — Full payment**
- Steps: Completed appointment drawer → **Record payment** → **Full balance** → method Cash → **Record payment**.
- Expected: Success toast with receipt number; invoice `paid`, paid = total, balance 0; payment disabled afterwards.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-40 — Partial payment**
- Steps: On another completed invoice → **Record payment** → enter amount less than balance → submit.
- Expected: Toast "Invoice partial"; invoice `partially paid`; remaining balance shown; recipient notification created.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-41 — Remaining balance collection**
- Steps: Reopen same invoice → **Record payment** → full remaining amount → submit.
- Expected: Invoice `paid`; balance 0; billing history shows two separate payments.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-42 — Invalid amounts (boundary)**
- Steps: Try `0`, negative, `99999` (exceeds balance), blank.
- Expected: Native/inline validation; no payment recorded; no partial state; balance unchanged.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-43 — Duplicate submission / retry**
- Steps: Double-click **Record payment**; then retry same request with same idempotency key (API-assisted if needed).
- Expected: Exactly one payment; retry returns original payment/receipt; no duplicate receipt.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-44 — Idempotency mismatch**
- Steps: Retry the same key with a different amount.
- Expected: `409 IDEMPOTENCY_MISMATCH`; no second payment.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### M. Receipt and billing history

**R-45 — Receipt retrieval**
- Steps: From R-39 receipt modal and from Billing page receipt link → inspect fields.
- Expected: Clinic name/address/phone/email, receipt number, invoice number, patient, appointment, doctor/service, payment amount/method/reference/status, totals and balance — all legible.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-46 — Receipt printing**
- Steps: Receipt modal → **Print** → inspect print preview.
- Expected: Receipt information only; no dashboard, sidebar, modal chrome, buttons or other app UI; no paid PDF dependency.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-47 — Billing history**
- Steps: Payments → inspect list, date filters, search by patient/receipt/reference, pagination.
- Expected: All payments with receipt numbers, amounts, methods, statuses, paid-at, recorded-by; search does not claim invoice-number filtering.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### N. Reports and authorized management

**R-48 — Reports**
- Steps: Reports → Overview, Appointments, Revenue, Utilization tabs.
- Expected: Data matches diary/billing; correct currency; no empty-state errors when data exists.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-49 — Staff and clinic management (clinic owner only)**
- Steps: Log in as `owner@sunrise.demo` → Settings → Team / Schedule / Booking / Services tabs; inspect and (if safe) make a reversible non-destructive change.
- Expected: Admin-only access; lists populate; role/status changes respect membership rules; receptionist cannot access.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-50 — Cross-clinic denial (separate sessions)**
- Steps: In a second browser profile/session log in as Lakeside owner; request Sunrise appointment/patient/queue/invoice/receipt/report/availability/notification URLs.
- Expected: Generic 404 `NOT_FOUND`, no cross-clinic data; public directory/profiles still 200.
- Actual: PENDING | Screenshot: PENDING | Defect: —

### O. Refresh, navigation, persistence

**R-51 — Hard refresh on key routes**
- Steps: Hard-refresh `/app`, `/app/appointments`, `/app/queue`, `/app/availability`, `/app/billing`, `/app/notifications`.
- Expected: Session restores; route stays; data matches pre-refresh state; no stale values.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-52 — Navigation after mutations**
- Steps: After R-41, navigate away and back to the appointment; open Billing; return to queue.
- Expected: Paid status, payment history and queue state current everywhere; no cached unpaid balance.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-53 — Session expiry / API error**
- Steps: Let session expire (or clear `cf_ctx`/token) and click a data-loaded control.
- Expected: Redirect to login with return path; no stale financial data rendered; no silent failure.
- Actual: PENDING | Screenshot: PENDING | Defect: —

**R-54 — Console check**
- Steps: With browser devtools open, repeat R-01, R-10, R-14, R-39, R-45.
- Expected: No uncaught JavaScript errors; expected 4xx responses are handled with UI feedback.
- Actual: PENDING | Screenshot: PENDING | Defect: —

---

## Tester reporting template (paste per case or batch)
```
R-01 | PASS | SHOT-R01 | DEF- — | notes: <optional>
R-02 | FAIL | SHOT-R02 | DEF-001: <one-line summary>
```
QA coordinator fills `Actual` in this document **only after** the above report is received. No application code will be changed during testing; defects are logged and triaged after the programme.
