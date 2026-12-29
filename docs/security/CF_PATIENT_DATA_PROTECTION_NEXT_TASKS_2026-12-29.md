# ClinicFlow Next Tasks: Patient Data Protection

For the AI coding assistant. Follows Phase 1.4. **This order replaces the phase order in the earlier roadmap.** The earlier rules and owner gates still apply.

Findings come from reading `d854804`, not from running it. Your working tree has uncommitted changes, so check each one against the current files first.

## Rules

1. One task at a time. Stop after each and wait for the owner.
2. Change only the files the task needs. Preserve all existing uncommitted work.
3. No commit, push, merge or deploy. No Docker or database unless the owner's message authorizes it.
4. Synthetic data only. No secrets or personal data in reports.
5. Never mark an owner decision or gate as approved.
6. If code differs from this file, stop and report.

## Task P1: Confirm the findings (read-only)

Trace and report file, function and line for:

- **S1a:** `backend/app/api/v1/public.py` `book` returns `AppointmentOut`, including patient name, phone, email and date of birth.
- **S1b:** `backend/app/services/patients.py` `find_or_create_patient` matches an existing patient on phone OR email, and fills blank fields from the caller's input.
- **S2:** `backend/app/services/auth.py` `register` links an unclaimed patient record on that match. Also check what happens when the match already belongs to another user.
- Every other caller of `find_patient` and `find_or_create_patient`.
- Database constraints that affect two patient records sharing a phone or email.
- What `frontend/src/pages/public/ClinicBooking.tsx` reads from the booking response, including what it saves in `sessionStorage`.

Done when: a short report lists each claim as confirmed, wrong or unclear, plus the exact files Tasks P2 to P4 would change.

## Task P2: Stop public booking returning patient data

Requires owner authorization.

1. Make v1 `POST /public/clinics/{slug}/book` return the same minimal shape as v2 (`PublicBookingConfirmation`, built by `public_booking_confirmation`).
2. Update `ClinicBooking.tsx` and its types to use only those fields.
3. Update tests that expect the old response: search `backend/tests` for `public/clinics`, and check `frontend/e2e`.
4. Add a test: book using another synthetic patient's phone; the response contains none of that patient's name, email, phone or date of birth. Include an idempotent replay.

Done when: the diff is limited to this change and test results are reported (or "not run").

## Task P3: Stop public booking attaching to existing records

Requires owner authorization and this decision: **how should a public booking that matches an existing patient be handled?**

Recommended: create a separate unverified record and let staff merge it. Never match or update an existing record from anonymous input.

1. Give the public path its own behavior; keep the staff path's matching unchanged.
2. If database constraints or the schema block this, stop and propose a migration. Do not write it yet.
3. Keep idempotency working: a replay must not create a second patient or appointment.
4. Tests: phone match, email match, both, no match, replay. The existing record stays byte-for-byte unchanged and gets no new appointment.

Done when: all five cases are covered and results reported.

## Task P4: Stop registration claiming records

Requires owner authorization and this decision: **how does a patient prove a record is theirs?**

Recommended for now: no automatic linking. Registration creates its own record; staff link old records after checking identity. One-time codes or email links can be designed later. Email verification alone does not prove ownership of a phone number.

1. Registration must never link or reuse a record based only on phone or email.
2. Do not change existing links in data. Propose a separate read-only check for links that may be wrong.
3. Tests: register with another patient's phone, with their email, and with a record already linked to another user. The new account sees no old appointments or invoices.

Done when: results are reported and any effect on real returning patients is described.

## Later (do not start)

P5 rate-limit header bypass and per-route limits. P6 staff invitation instead of admin-set passwords. P7 restricted database role and two-clinic tests. P8 D-S3A-02 conditions, then the policy work.

CI currently connects to PostgreSQL as a superuser, so a passing run does not prove tenant isolation. That is addressed in P7.

## Report format

Task ID; files changed; what and why; tests added; test results or "not run"; what is unknown; decisions needed. Keep it under 60 lines. Then stop.
