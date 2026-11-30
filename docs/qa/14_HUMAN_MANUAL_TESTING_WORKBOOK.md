# ClinicFlow — 14. Human Manual Testing Workbook

**Document ID:** CF-HMT-WB-001
**Version:** 1.0
**Status:** WORKBOOK — NO TEST HAS BEEN EXECUTED
**Audience:** Project owner / Tester 1 (human)
**System under test:** ClinicFlow (FastAPI + React multi-tenant clinic demo)
**Prepared from:** `docs/qa/M5_RECEPTIONIST_OPERATIONS_MANUAL_TEST.md` (original 54 cases R-01…R-54) and `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md` (environment, roles, evidence rules).

> This workbook is a **blank working document**. Every case below is `NOT TESTED`.
> No result, opinion, screenshot reference or defect has been pre-populated.
> The QA coordinator prepared instructions only; the human tester performs every action
> and fills in the actual-result fields. **Never mark PASS without actually performing the test.**

## Overall testing dashboard

| Test ID | Test case | Status | Date tested | Screenshot available | Opinion recorded | Defect found |
|---|---|---|---|---|---|---|
| R-01 | Receptionist login (happy path) | NOT TESTED |  |  |  |  |
| R-02 | Invalid credentials | NOT TESTED |  |  |  |  |
| R-03 | Logout and session termination | NOT TESTED |  |  |  |  |
| R-04 | Dashboard metrics (reception) | NOT TESTED |  |  |  |  |
| R-05 | Dashboard navigation links | NOT TESTED |  |  |  |  |
| R-06 | Role restriction: Settings | NOT TESTED |  |  |  |  |
| R-07 | Search by name | NOT TESTED |  |  |  |  |
| R-08 | Search by phone / patient number | NOT TESTED |  |  |  |  |
| R-09 | Empty and boundary search | NOT TESTED |  |  |  |  |
| R-10 | Create scheduled appointment | NOT TESTED |  |  |  |  |
| R-11 | Missing patient selection (negative) | NOT TESTED |  |  |  |  |
| R-12 | Duplicate booking / conflict | NOT TESTED |  |  |  |  |
| R-13 | Boundary date range | NOT TESTED |  |  |  |  |
| R-14 | Create walk-in | NOT TESTED |  |  |  |  |
| R-15 | Walk-in duplicate submission | NOT TESTED |  |  |  |  |
| R-16 | Walk-in in diary | NOT TESTED |  |  |  |  |
| R-17 | Public directory (anonymous) | NOT TESTED |  |  |  |  |
| R-18 | Public profile and booking | NOT TESTED |  |  |  |  |
| R-19 | Reception sees public booking | NOT TESTED |  |  |  |  |
| R-20 | Diary filters | NOT TESTED |  |  |  |  |
| R-21 | Appointment search | NOT TESTED |  |  |  |  |
| R-22 | Empty filter state | NOT TESTED |  |  |  |  |
| R-23 | Authorized reschedule | NOT TESTED |  |  |  |  |
| R-24 | Reschedule boundary | NOT TESTED |  |  |  |  |
| R-25 | Cancel appointment | NOT TESTED |  |  |  |  |
| R-26 | Duplicate cancel | NOT TESTED |  |  |  |  |
| R-27 | Check-in | NOT TESTED |  |  |  |  |
| R-28 | Duplicate check-in | NOT TESTED |  |  |  |  |
| R-29 | Queue visibility | NOT TESTED |  |  |  |  |
| R-30 | Call → Start | NOT TESTED |  |  |  |  |
| R-31 | Complete visit | NOT TESTED |  |  |  |  |
| R-32 | Invalid progression | NOT TESTED |  |  |  |  |
| R-33 | Doctor announces 30-min delay | NOT TESTED |  |  |  |  |
| R-34 | Invalid delay duration | NOT TESTED |  |  |  |  |
| R-35 | Emergency unavailability (unknown return) | NOT TESTED |  |  |  |  |
| R-36 | Restore availability | NOT TESTED |  |  |  |  |
| R-37 | Reception coordination | NOT TESTED |  |  |  |  |
| R-38 | Other doctor's availability denied | NOT TESTED |  |  |  |  |
| R-39 | Full payment | NOT TESTED |  |  |  |  |
| R-40 | Partial payment | NOT TESTED |  |  |  |  |
| R-41 | Remaining balance collection | NOT TESTED |  |  |  |  |
| R-42 | Invalid amounts (boundary) | NOT TESTED |  |  |  |  |
| R-43 | Duplicate submission / retry | NOT TESTED |  |  |  |  |
| R-44 | Idempotency mismatch | NOT TESTED |  |  |  |  |
| R-45 | Receipt retrieval | NOT TESTED |  |  |  |  |
| R-46 | Receipt printing | NOT TESTED |  |  |  |  |
| R-47 | Billing history | NOT TESTED |  |  |  |  |
| R-48 | Reports | NOT TESTED |  |  |  |  |
| R-49 | Staff and clinic management (clinic owner only) | NOT TESTED |  |  |  |  |
| R-50 | Cross-clinic denial (separate sessions) | NOT TESTED |  |  |  |  |
| R-51 | Hard refresh on key routes | NOT TESTED |  |  |  |  |
| R-52 | Navigation after mutations | NOT TESTED |  |  |  |  |
| R-53 | Session expiry / API error | NOT TESTED |  |  |  |  |
| R-54 | Console check | NOT TESTED |  |  |  |  |

**Summary counters (update after each testing session):**

- Total cases: 54
- PASS: 0
- FAIL: 0
- PARTIAL: 0
- BLOCKED: 0
- NOT TESTED: 54
- Defects found: 0
- Cases with screenshots: 0
- Cases with written opinions: 0

## Human testing instructions

1. You may complete cases in **any order** where dependencies permit. Several cases depend on earlier setup; the preconditions say what is needed.
2. There is **no requirement to finish all 54 cases in one sitting**. Work over several days or weeks if needed.
3. **Save this Markdown document after each testing session.**
4. **Never mark PASS without actually performing the test.** `NOT TESTED` is the honest default.
5. Record defects **immediately**, even if they appear minor. Use P0 (blocker) … P3 (cosmetic).
6. Include screenshots wherever possible. Name them `SHOT-<TestID>.png` and store them beside this workbook or in your agreed evidence folder.
7. Write **honest personal opinions**, not only technical observations. This feedback is for product polish.
8. If a case cannot be tested, mark `BLOCKED` or `NOT TESTED` and explain exactly what stopped you.
9. **Never use real patient data or real payment credentials.** Use only synthetic names, reserved phone ranges and `example.test` emails.
10. Use only the **approved disposable environment**: frontend `http://localhost:5175`, backend `http://127.0.0.1:8010`, database `127.0.0.1:55432/clinicflow_rls_test`. Never use a shared or production database.
11. Do not run the automated `pytest` suite while executing manual cases — it drops and recreates the disposable database.
12. Do not modify application code, migrations, roles, grants or policies to make a test pass. A mismatch is a FAIL plus a defect.

### Account aliases used in this workbook

| Alias | Role | How to obtain |
|---|---|---|
| `SUN-RECEP` | Sunrise receptionist | Login page demo quick-fill button **Receptionist** |
| `SUN-ADMIN` | Sunrise clinic owner/admin | Login page demo quick-fill button **Clinic owner** |
| `SUN-DOC` | Sunrise doctor | Login page demo quick-fill button **Doctor** |
| `SUN-PAT` | Sunrise patient | Login page demo quick-fill button **Patient** |
| `LAK-ADMIN` | Lakeside clinic owner | Log in with the Lakeside owner demo account from the login page |
| `ANON` | Signed-out visitor | Private/incognito browser window |

> The demo password is obtained from the environment owner or the login page quick-fill; it is deliberately **not printed in this workbook**.

---

## Original 54 manual test cases

### R-01 — Receptionist login (happy path)

**Purpose:** Confirms the receptionist can authenticate and receives the correct clinic context — every later case depends on this.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- ClinicFlow frontend open; disposable environment seeded; browser profile `SUN-RECEP` available.

**Manual testing steps:**
- [ ] Step 1: Open the login page in the SUN-RECEP profile.
- [ ] Step 2: Click the **Receptionist** demo quick-fill button and confirm the email field shows the receptionist demo address.
- [ ] Step 3: Click **Sign in** and wait for the workspace to load.
- [ ] Step 4: Note the clinic name, role label and user name shown in the header.

**Expected results:**
- [ ] You land on `/app` and the header shows Sunrise Family Clinic / Receptionist / the seeded receptionist name.
- [ ] The dashboard shows today's appointment and queue metrics with INR currency.
- [ ] No error message and no uncaught browser console error.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-02 — Invalid credentials

**Purpose:** Verifies failed authentication is safe and does not leak account existence or grant partial access.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- No active session in the chosen browser profile.

**Manual testing steps:**
- [ ] Step 1: Open the login page.
- [ ] Step 2: Enter the receptionist demo email and an intentionally wrong password (never a real credential).
- [ ] Step 3: Click **Sign in**.
- [ ] Step 4: Attempt to open `/app/appointments` directly in the address bar.

**Expected results:**
- [ ] Login is rejected with a clear inline error; the message does not reveal whether the account exists.
- [ ] You remain on the login page and no clinic session is created.
- [ ] Direct navigation to a protected route redirects back to login.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-03 — Logout and session termination

**Purpose:** Confirms sessions are actually terminated client-side and server-side, which matters on shared desks.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- You are logged in as receptionist from R-01.

**Manual testing steps:**
- [ ] Step 1: Click the avatar menu in the top-right (initials shown for the receptionist).
- [ ] Step 2: Choose **Log out**.
- [ ] Step 3: Press the browser Back button.
- [ ] Step 4: Try to open `/app/billing` directly.

**Expected results:**
- [ ] You are returned to a public/login page.
- [ ] Back does not display cached clinic data.
- [ ] Protected routes require sign-in again; no stale patient or payment data is visible.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-04 — Dashboard metrics (reception)

**Purpose:** Checks that the front-desk home screen is trustworthy before a client demonstration.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in as receptionist with the seeded demo data present.

**Manual testing steps:**
- [ ] Step 1: Open `/app` and read the four metric cards (appointments today, waiting/in consult, collected, outstanding).
- [ ] Step 2: Open the appointment diary in another tab and count today's visits by status.
- [ ] Step 3: Open the live queue and count active waiting/in-consult patients.
- [ ] Step 4: Compare the counts and currency with the dashboard.

**Expected results:**
- [ ] Appointment counts match the diary for the same date.
- [ ] Waiting/in-consult counts match the live queue.
- [ ] Money values use INR and are not blank or placeholder zeros when data exists.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-05 — Dashboard navigation links

**Purpose:** Validates navigation and role-based menu filtering.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in as receptionist.

**Manual testing steps:**
- [ ] Step 1: From `/app`, click each sidebar link in turn: Appointments, Availability, Live queue, Patients, Payments, Reports, Notifications.
- [ ] Step 2: Note the page reached for each link.
- [ ] Step 3: Return to the dashboard after each check.
- [ ] Step 4: Look for role-inappropriate links.

**Expected results:**
- [ ] Every listed link opens the correct named page without a 404 or blank screen.
- [ ] The active navigation item is highlighted.
- [ ] No Settings link is shown to a receptionist.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-06 — Role restriction: Settings

**Purpose:** Confirms clinic-admin-only configuration is not reachable by a receptionist.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in as receptionist.

**Manual testing steps:**
- [ ] Step 1: Type `/app/settings` directly in the address bar and press Enter.
- [ ] Step 2: Observe the rendered page and any redirect.
- [ ] Step 3: Try the same URL again after a hard refresh.
- [ ] Step 4: Record any admin controls that remain visible.

**Expected results:**
- [ ] Access is denied or redirected; no clinic settings controls are rendered.
- [ ] No configuration data is exposed in the page source or network responses.
- [ ] Behaviour is identical after refresh.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-07 — Search by name

**Purpose:** Verifies patient lookup returns correct, tenant-scoped results.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in; synthetic patients exist in Sunrise.

**Manual testing steps:**
- [ ] Step 1: Open the Patients page.
- [ ] Step 2: Type `Rohan` into the patient search field.
- [ ] Step 3: Wait for results and inspect the rows.
- [ ] Step 4: Clear the search field.

**Expected results:**
- [ ] Matching Sunrise patients are returned with patient number and contact details.
- [ ] No patients from Lakeside or other clinics appear.
- [ ] Clearing the field restores the normal list.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-08 — Search by phone / patient number

**Purpose:** Checks additional lookup keys used at a busy front desk.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in; know a synthetic patient's phone and patient number from R-07.

**Manual testing steps:**
- [ ] Step 1: In Patients search, enter the synthetic patient's phone number.
- [ ] Step 2: Clear and enter the patient number (for example a P-#### value).
- [ ] Step 3: Open the patient detail from one result.
- [ ] Step 4: Return to the list.

**Expected results:**
- [ ] Each search returns exactly the intended synthetic patient.
- [ ] Detail view shows the correct name, number and contact information.
- [ ] No cross-clinic record is reachable.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-09 — Empty and boundary search

**Purpose:** Covers empty and boundary inputs that often reveal fragile search implementations.

**Priority:** Medium
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in on the Patients page.

**Manual testing steps:**
- [ ] Step 1: Search for a string that cannot match (for example `zzzzzz`).
- [ ] Step 2: Clear and search with a single character (for example `R`).
- [ ] Step 3: Inspect the result area for each.
- [ ] Step 4: Press Enter in the search field.

**Expected results:**
- [ ] No-match search shows a clear empty state, not an error or stale rows.
- [ ] Single-character search behaves consistently and does not hang or dump the whole database.
- [ ] No console error is produced.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-10 — Create scheduled appointment

**Purpose:** Core booking flow used throughout the demonstration.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in; an available future slot exists for a Sunrise doctor.

**Manual testing steps:**
- [ ] Step 1: Open Appointments and click **New appointment**.
- [ ] Step 2: Keep **Scheduled visit**, select a doctor and a service, then choose an available slot from the day strip.
- [ ] Step 3: Choose **Existing** patient and select a synthetic patient from the search results.
- [ ] Step 4: Click **Create appointment** and find the new row in the diary.

**Expected results:**
- [ ] A success confirmation is shown with an appointment reference.
- [ ] The new appointment appears with status `confirmed`, an `unpaid` invoice and the correct fee.
- [ ] The selected doctor, service and time are shown exactly as chosen.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-11 — Missing patient selection (negative)

**Purpose:** Confirms client-side validation prevents incomplete bookings.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- New appointment modal open with doctor, service and slot selected.

**Manual testing steps:**
- [ ] Step 1: Leave the patient unselected.
- [ ] Step 2: Click **Create appointment**.
- [ ] Step 3: Read the validation message.
- [ ] Step 4: Confirm no new appointment was created in the diary.

**Expected results:**
- [ ] Submission is blocked with 'Select a patient from the search results.'
- [ ] No request creates an appointment; the modal stays open with your other choices intact.
- [ ] No console error.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-12 — Duplicate booking / conflict

**Purpose:** Protects against double-booking during a live demonstration.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A fresh slot and synthetic patient available.

**Manual testing steps:**
- [ ] Step 1: Fill a scheduled appointment as in R-10.
- [ ] Step 2: Double-click **Create appointment** quickly.
- [ ] Step 3: After it succeeds, try to book the same slot again for the same or another patient.
- [ ] Step 4: Count the resulting appointments in the diary.

**Expected results:**
- [ ] Exactly one appointment is created for the first submission; the submit button is disabled while pending.
- [ ] The conflicting second booking is rejected with a slot-unavailable message.
- [ ] No duplicate confirmation or invoice appears.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-13 — Boundary date range

**Purpose:** Tests scheduling boundaries that protect the diary integrity.

**Priority:** Medium
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- New appointment modal open with a doctor and service selected.

**Manual testing steps:**
- [ ] Step 1: Inspect the slot picker for today and tomorrow.
- [ ] Step 2: Move the day strip to the furthest available date.
- [ ] Step 3: Look for any selectable past day or date beyond the configured booking window.
- [ ] Step 4: Select a day with no slots and observe the message.

**Expected results:**
- [ ] No past or out-of-window date can be booked.
- [ ] Days with no availability show a clear 'no open slots' message.
- [ ] Slot labels use the clinic timezone.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-14 — Create walk-in

**Purpose:** Demonstrates the fastest front-desk intake path.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in; synthetic patient available.

**Manual testing steps:**
- [ ] Step 1: Open **New appointment** and switch to **Walk-in**.
- [ ] Step 2: Select a doctor and service; select an existing synthetic patient.
- [ ] Step 3: Click **Add walk-in to queue**.
- [ ] Step 4: Open the Live queue and find the new token.

**Expected results:**
- [ ] The appointment is created as checked-in and immediately appears in the waiting queue with a token number.
- [ ] An unpaid invoice exists for the walk-in at the service fee.
- [ ] The queue entry shows the correct patient and doctor.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-15 — Walk-in duplicate submission

**Purpose:** Duplicate protection for walk-in intake.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Walk-in modal filled with doctor, service and patient.

**Manual testing steps:**
- [ ] Step 1: Double-click **Add walk-in to queue**.
- [ ] Step 2: Wait for the modal to close.
- [ ] Step 3: Open the Live queue and count tokens for that patient.
- [ ] Step 4: Open the diary and count appointments for that patient today.

**Expected results:**
- [ ] Exactly one walk-in appointment and one queue token are created.
- [ ] The submit control is disabled during the request.
- [ ] No duplicate invoice is shown.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-16 — Walk-in in diary

**Purpose:** Confirms the diary reflects the walk-in accurately.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A walk-in was just created in R-14.

**Manual testing steps:**
- [ ] Step 1: Open the appointment diary for today.
- [ ] Step 2: Find the walk-in row.
- [ ] Step 3: Open its drawer and read status, source and invoice fields.
- [ ] Step 4: Close the drawer.

**Expected results:**
- [ ] Row shows source `Walk-in`, status `Checked in`, and unpaid balance equal to the service fee.
- [ ] Drawer shows patient, doctor, service, branch, fee and queue token.
- [ ] Timeline includes the walk-in registration event.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-17 — Public directory (anonymous)

**Purpose:** Proves public discovery remains multi-clinic and anonymous.

**Priority:** High
**User role:** ANON (no login)

**Preconditions:**
- Use a signed-out browser profile or private window.

**Manual testing steps:**
- [ ] Step 1: Open the public root URL in the ANON profile.
- [ ] Step 2: Inspect the clinic list without signing in.
- [ ] Step 3: Open the directory link from the header if present.
- [ ] Step 4: Count the clinics shown.

**Expected results:**
- [ ] At least two clinics (Sunrise Family Clinic and Lakeside Multispecialty) are listed with location and service/doctor counts.
- [ ] No login or membership is required.
- [ ] No private clinic data is exposed.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-18 — Public profile and booking

**Purpose:** End-to-end public booking that reception must later see.

**Priority:** Critical
**User role:** ANON (no login)

**Preconditions:**
- Public directory accessible.

**Manual testing steps:**
- [ ] Step 1: Open `/c/sunrise` from the directory.
- [ ] Step 2: Select a service, then a doctor, then a day and an available slot.
- [ ] Step 3: Enter synthetic patient name, phone and optional email.
- [ ] Step 4: Click **Confirm appointment**.

**Expected results:**
- [ ] Confirmation page shows a booking reference, patient name, doctor, date, time and fee.
- [ ] Wording states payment is at the clinic.
- [ ] No account creation is required.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-19 — Reception sees public booking

**Purpose:** Validates that public bookings propagate into the reception workflow.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Booking reference from R-18 recorded in your private notes.

**Manual testing steps:**
- [ ] Step 1: Sign in as receptionist.
- [ ] Step 2: Open the appointment diary and switch to the date of the public booking (often Tomorrow).
- [ ] Step 3: Search or scan for the reference from R-18.
- [ ] Step 4: Open the appointment drawer.

**Expected results:**
- [ ] The booking is visible with source `Online` and status `confirmed`.
- [ ] Patient details and fee match the public confirmation.
- [ ] An unpaid invoice exists.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-20 — Diary filters

**Purpose:** Diary filtering is the main daily navigation aid.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in with several seeded appointments.

**Manual testing steps:**
- [ ] Step 1: Open the appointment diary.
- [ ] Step 2: Switch between Today and Tomorrow.
- [ ] Step 3: Filter by one doctor, then by one status.
- [ ] Step 4: Combine a doctor and status filter.

**Expected results:**
- [ ] The table updates to the correct subset for each filter.
- [ ] Columns TIME, PATIENT, DOCTOR/SERVICE, STATUS, PAYMENT and SOURCE are readable.
- [ ] Filter combinations do not produce duplicate or stale rows.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-21 — Appointment search

**Purpose:** Verifies fast lookup during a client demonstration.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in; know a booking reference and a synthetic patient name.

**Manual testing steps:**
- [ ] Step 1: In the diary search field, enter an appointment reference.
- [ ] Step 2: Clear and search by patient name.
- [ ] Step 3: Clear and search by phone number if supported.
- [ ] Step 4: Clear the field.

**Expected results:**
- [ ] Matching appointments are returned; non-matching rows disappear.
- [ ] Results are limited to the active clinic.
- [ ] Clearing restores the previous filtered list.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-22 — Empty filter state

**Purpose:** Covers loading, empty and recovery states.

**Priority:** Medium
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in on the appointment diary.

**Manual testing steps:**
- [ ] Step 1: Choose a doctor/status combination known to have no visits on the selected date.
- [ ] Step 2: Inspect the table area.
- [ ] Step 3: Reload the page.
- [ ] Step 4: Clear the filters.

**Expected results:**
- [ ] A clear empty state is displayed instead of stale rows.
- [ ] Reload does not crash or show unrelated data.
- [ ] Clearing filters restores the normal diary.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-23 — Authorized reschedule

**Purpose:** Rescheduling must be explicit and fully recorded.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A confirmed appointment with a future start exists.

**Manual testing steps:**
- [ ] Step 1: Open the appointment drawer and note the original date/time.
- [ ] Step 2: Click **Reschedule** and choose a different available slot.
- [ ] Step 3: Confirm the change.
- [ ] Step 4: Reopen the drawer and inspect the timeline.

**Expected results:**
- [ ] The appointment start time changes to the chosen slot.
- [ ] A history/timeline entry records the reschedule and the previous time.
- [ ] Patient and staff notifications are created; no double-booking occurs.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-24 — Reschedule boundary

**Purpose:** Prevents accidental corruption of visit records.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A completed or cancelled appointment and an occupied slot are available.

**Manual testing steps:**
- [ ] Step 1: Try to reschedule a completed appointment.
- [ ] Step 2: Try to reschedule a cancelled appointment.
- [ ] Step 3: For a confirmed appointment, attempt to choose an already occupied slot through the API or UI if offered.
- [ ] Step 4: Reopen the original appointment to confirm no change.

**Expected results:**
- [ ] Invalid-state reschedules are rejected with a clear message.
- [ ] Unavailable slots cannot be selected or are rejected on save.
- [ ] The original booking remains unchanged.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-25 — Cancel appointment

**Purpose:** Cancellation must preserve history and void billing.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A confirmed appointment exists that is safe to cancel in the disposable environment.

**Manual testing steps:**
- [ ] Step 1: Open the appointment drawer.
- [ ] Step 2: Click **Cancel** and enter a reason.
- [ ] Step 3: Confirm the cancellation.
- [ ] Step 4: Open the linked invoice.

**Expected results:**
- [ ] Appointment status becomes `cancelled` and the timeline records the cancellation with reason.
- [ ] The invoice status becomes `void`.
- [ ] The appointment cannot be paid afterwards.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-26 — Duplicate cancel

**Purpose:** Duplicate-operation safety for cancellations.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- An appointment was just cancelled in R-25.

**Manual testing steps:**
- [ ] Step 1: Try to cancel the same appointment again from the drawer.
- [ ] Step 2: If the button is still visible, double-click confirm.
- [ ] Step 3: Inspect the timeline and any error message.
- [ ] Step 4: Reload the page.

**Expected results:**
- [ ] A second cancellation is rejected with a conflict/state message.
- [ ] No duplicate cancellation history entries appear.
- [ ] Status remains `cancelled` after reload.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-27 — Check-in

**Purpose:** The bridge between booking and the live queue.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A confirmed appointment for today exists.

**Manual testing steps:**
- [ ] Step 1: Open today's appointment drawer for a confirmed visit.
- [ ] Step 2: Click **Check in**.
- [ ] Step 3: Open the Live queue.
- [ ] Step 4: Find the generated queue token.

**Expected results:**
- [ ] Appointment status becomes `checked_in`.
- [ ] A queue entry with a sequential token and check-in timestamp appears.
- [ ] No duplicate queue entry exists.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-28 — Duplicate check-in

**Purpose:** Prevents queue token duplication.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- The appointment from R-27 is already checked in.

**Manual testing steps:**
- [ ] Step 1: Reopen the same appointment drawer.
- [ ] Step 2: Click **Check in** again if the button is available; otherwise double-click the original action.
- [ ] Step 3: Inspect the queue list.
- [ ] Step 4: Inspect the appointment timeline.

**Expected results:**
- [ ] A second check-in is rejected or the button is unavailable.
- [ ] Only one queue token exists for the appointment.
- [ ] Timeline shows a single check-in event.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-29 — Queue visibility

**Purpose:** Queue visibility is central to the front-desk demonstration.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Several checked-in patients exist in the queue.

**Manual testing steps:**
- [ ] Step 1: Open the Live queue.
- [ ] Step 2: Inspect Waiting, Called, In consult and Completed columns and the counters.
- [ ] Step 3: Wait through at least one automatic refresh cycle.
- [ ] Step 4: Open a patient card and note the token number.

**Expected results:**
- [ ] Tokens are ordered and counters equal the visible cards.
- [ ] Cards show patient, doctor, time and status.
- [ ] Automatic refresh does not duplicate cards or lose state.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-30 — Call → Start

**Purpose:** Valid patient progression through the queue.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A waiting queue token exists.

**Manual testing steps:**
- [ ] Step 1: On a waiting card, click **Call** and observe the status.
- [ ] Step 2: Click **Start** (or start directly if supported).
- [ ] Step 3: Open the linked appointment drawer.
- [ ] Step 4: Return to the queue.

**Expected results:**
- [ ] Queue status progresses from waiting to called to in_progress.
- [ ] Appointment status becomes `in_progress`.
- [ ] The card moves to the In consult column without duplication.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-31 — Complete visit

**Purpose:** Completion is the precondition for payment collection.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A queue entry is in progress.

**Manual testing steps:**
- [ ] Step 1: On the in-consult card, click **Complete visit**.
- [ ] Step 2: Inspect the queue column and the appointment drawer.
- [ ] Step 3: Check the invoice status.
- [ ] Step 4: Reload the queue.

**Expected results:**
- [ ] Queue status becomes `done` and the appointment status becomes `completed`.
- [ ] The visit timeline is updated with the completion event.
- [ ] The invoice exists and remains unpaid, ready for checkout.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-32 — Invalid progression

**Purpose:** Guards against double-completion.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A done/skipped queue entry exists.

**Manual testing steps:**
- [ ] Step 1: Try to **Start** a done or skipped entry.
- [ ] Step 2: If possible, try to **Complete visit** twice on the same in-progress entry.
- [ ] Step 3: Inspect any error messages.
- [ ] Step 4: Reload and confirm stable status.

**Expected results:**
- [ ] Invalid transitions are rejected with a conflict message.
- [ ] No repeated completion history is created.
- [ ] Appointment and queue states remain consistent after reload.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-33 — Doctor announces 30-min delay

**Purpose:** Core M4 disruption workflow with no silent schedule change.

**Priority:** Critical
**User role:** SUN-DOC (doctor)

**Preconditions:**
- Doctor is logged in and has future appointments.

**Manual testing steps:**
- [ ] Step 1: Sign in as the Sunrise doctor.
- [ ] Step 2: Open Availability.
- [ ] Step 3: Click **Announce delay**, choose **30 min**, then confirm.
- [ ] Step 4: Inspect the status, affected appointments and a patient's notification in a separate patient session.

**Expected results:**
- [ ] Status becomes `delayed` and the active exception shows a 30-minute delay.
- [ ] Affected appointments show original and estimated times; original booked times are unchanged.
- [ ] Affected patients receive an in-app doctor-delay notification.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-34 — Invalid delay duration

**Purpose:** Boundary validation for delay durations.

**Priority:** High
**User role:** SUN-DOC (doctor)

**Preconditions:**
- Doctor logged in on the Availability page.

**Manual testing steps:**
- [ ] Step 1: Open the delay modal.
- [ ] Step 2: Try a custom value of 7 minutes and submit.
- [ ] Step 3: Try 600 minutes and submit.
- [ ] Step 4: Try 0 and a negative value, then cancel.

**Expected results:**
- [ ] Each invalid duration is rejected with validation text.
- [ ] No exception is created and status remains unchanged.
- [ ] No console error.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-35 — Emergency unavailability (unknown return)

**Purpose:** Emergency workflow must never auto-cancel or auto-reschedule.

**Priority:** Critical
**User role:** SUN-DOC (doctor)

**Preconditions:**
- Doctor logged in; no active exception.

**Manual testing steps:**
- [ ] Step 1: On Availability, click **Unavailable**.
- [ ] Step 2: Tick **Return time unknown**.
- [ ] Step 3: Confirm the action.
- [ ] Step 4: Inspect status, affected appointments and reception view in a second session.

**Expected results:**
- [ ] Status becomes `temporarily_unavailable` with return time unknown.
- [ ] Affected appointments are flagged for reception; none are cancelled or rescheduled.
- [ ] Patient notifications use neutral wording and do not claim SMS/WhatsApp delivery.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-36 — Restore availability

**Purpose:** Restoration must preserve the full exception history.

**Priority:** Critical
**User role:** SUN-DOC (doctor)

**Preconditions:**
- An active delay or unavailability exception exists.

**Manual testing steps:**
- [ ] Step 1: On Availability, click **Restore**.
- [ ] Step 2: Inspect status and exception history.
- [ ] Step 3: Check that previously rescheduled appointments (if any) kept their new times.
- [ ] Step 4: Ask reception to confirm the status in their view.

**Expected results:**
- [ ] Status returns to `available` and the exception is marked resolved in history.
- [ ] No appointment changes are undone.
- [ ] Reception sees the restored status after refresh.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-37 — Reception coordination

**Purpose:** Tracks front-desk handling of disrupted visits.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A doctor delay/unavailability has produced affected appointments.

**Manual testing steps:**
- [ ] Step 1: Open Availability as receptionist.
- [ ] Step 2: Find an affected appointment and click **Contacted**.
- [ ] Step 3: If an authorized reschedule was performed, mark **Rescheduled**; then mark **Done**.
- [ ] Step 4: Reload and inspect the coordination status and times.

**Expected results:**
- [ ] Coordination status updates and persists after refresh.
- [ ] Original, estimated and actually rescheduled times remain clearly distinguishable.
- [ ] No automatic appointment change occurs from coordination alone.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-38 — Other doctor's availability denied

**Purpose:** Doctor self-scope is a hard security boundary.

**Priority:** Critical
**User role:** SUN-DOC (doctor)

**Preconditions:**
- Doctor logged in; know another Sunrise doctor's identifier from a staff view.

**Manual testing steps:**
- [ ] Step 1: As the doctor, try to set another doctor's availability through any exposed UI control or direct API call.
- [ ] Step 2: Use the other doctor's identifier in the request body where a field exists.
- [ ] Step 3: Record the response.
- [ ] Step 4: Confirm the other doctor's status is unchanged.

**Expected results:**
- [ ] The request is denied with a generic not-found response; no data is leaked.
- [ ] The other doctor's exception list is unchanged.
- [ ] No console error reveals private data.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-39 — Full payment

**Purpose:** Primary checkout path for a completed visit.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A completed appointment with an unpaid invoice exists (from R-31).

**Manual testing steps:**
- [ ] Step 1: Open that appointment drawer and click **Record payment**.
- [ ] Step 2: Confirm the pre-filled amount equals the full balance; choose Cash.
- [ ] Step 3: Click **Record payment** once.
- [ ] Step 4: Read the confirmation and reopen the invoice.

**Expected results:**
- [ ] A success toast names the receipt number.
- [ ] Invoice status is `paid`, paid equals total and balance is zero.
- [ ] The payment button is no longer offered for a zero balance.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-40 — Partial payment

**Purpose:** Partial settlement must be recorded without losing the balance.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Another completed appointment with an unpaid invoice exists.

**Manual testing steps:**
- [ ] Step 1: Open its drawer and click **Record payment**.
- [ ] Step 2: Enter an amount smaller than the balance (for example half).
- [ ] Step 3: Submit once.
- [ ] Step 4: Inspect the drawer after the receipt modal closes.

**Expected results:**
- [ ] Success message indicates a partial payment and names the receipt.
- [ ] Invoice status is `partially paid` with the correct remaining balance.
- [ ] Payment history shows one payment.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-41 — Remaining balance collection

**Purpose:** Completes the multi-payment settlement flow.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- The invoice from R-40 has a remaining balance.

**Manual testing steps:**
- [ ] Step 1: Reopen the same appointment and the payment modal.
- [ ] Step 2: Enter exactly the remaining balance.
- [ ] Step 3: Submit once.
- [ ] Step 4: Open Billing and filter/search for the patient or receipt.

**Expected results:**
- [ ] Invoice becomes `paid` with zero balance.
- [ ] Billing history shows two separate payment records with distinct receipt numbers.
- [ ] No duplicate or negative balance appears.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-42 — Invalid amounts (boundary)

**Purpose:** Financial boundary checks prevent bad data.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Payment modal open on an invoice with a positive balance.

**Manual testing steps:**
- [ ] Step 1: Enter `0` and try to submit.
- [ ] Step 2: Enter a negative value and try to submit.
- [ ] Step 3: Enter an amount greater than the balance and submit.
- [ ] Step 4: Leave the amount blank and submit.

**Expected results:**
- [ ] Zero, negative and blank values are blocked with validation.
- [ ] An excessive amount is rejected with a maximum-balance message.
- [ ] No payment or partial financial state is created.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-43 — Duplicate submission / retry

**Purpose:** Prevents duplicate financial records under retry/lost-response conditions.

**Priority:** Critical
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A payment is about to be submitted; a REST client is available for the retry check.

**Manual testing steps:**
- [ ] Step 1: Double-click **Record payment** for a valid amount.
- [ ] Step 2: After success, count payment rows for that invoice in Billing.
- [ ] Step 3: If API-assisted retry is available, repeat the same request with the same idempotency key.
- [ ] Step 4: Count payments again.

**Expected results:**
- [ ] Exactly one payment is created for the first submission.
- [ ] A retry with the same key returns the original payment and receipt, not a new one.
- [ ] No duplicate receipt number is shown.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-44 — Idempotency mismatch

**Purpose:** Confirms key reuse with a different payload is detected.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- A completed payment with its idempotency key is available (API-assisted case).

**Manual testing steps:**
- [ ] Step 1: Repeat the successful payment request using the same idempotency key.
- [ ] Step 2: Change only the amount in the repeated payload.
- [ ] Step 3: Submit and record the response code/message.
- [ ] Step 4: Count payments for the invoice.

**Expected results:**
- [ ] The request is rejected with `IDEMPOTENCY_MISMATCH` (409).
- [ ] No second payment is created and the original receipt is unchanged.
- [ ] The UI, if used, shows a clear error.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-45 — Receipt retrieval

**Purpose:** Receipt is the client-visible proof of payment.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- At least one payment was recorded.

**Manual testing steps:**
- [ ] Step 1: From the payment success modal, inspect the receipt.
- [ ] Step 2: Open Billing and locate the same payment; open its receipt again.
- [ ] Step 3: Compare both views.
- [ ] Step 4: Record any missing field.

**Expected results:**
- [ ] Receipt shows clinic name/address/contact, receipt and invoice numbers, patient, appointment reference, doctor/service, payment amount/method/status, totals and balance.
- [ ] Both entry points show the same receipt information.
- [ ] Text is legible without horizontal scrolling.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-46 — Receipt printing

**Purpose:** Client-facing print quality and data isolation.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Receipt modal open.

**Manual testing steps:**
- [ ] Step 1: Click **Print** in the receipt modal.
- [ ] Step 2: In the browser print preview, inspect every page.
- [ ] Step 3: Confirm what is and is not included.
- [ ] Step 4: Cancel the print dialog without printing if you do not want a copy.

**Expected results:**
- [ ] Print output contains the receipt information only.
- [ ] No dashboard, sidebar, modal buttons or other application UI appears.
- [ ] No external or paid PDF service is involved.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-47 — Billing history

**Purpose:** Verifies historical payment records are usable.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Several payments exist in the disposable environment.

**Manual testing steps:**
- [ ] Step 1: Open Payments/Billing.
- [ ] Step 2: Inspect columns, date filters and pagination.
- [ ] Step 3: Search by patient name and by receipt number.
- [ ] Step 4: Open one receipt from the list.

**Expected results:**
- [ ] Rows show receipt number, invoice, patient, amount, method, status, paid-at and recorded-by.
- [ ] Filters and pagination return stable, ordered results.
- [ ] Search matches patient/receipt/reference; it does not falsely claim invoice-number search.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-48 — Reports

**Purpose:** Reports are often requested in clinic owner demonstrations.

**Priority:** Medium
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in with seeded data.

**Manual testing steps:**
- [ ] Step 1: Open Reports.
- [ ] Step 2: Visit Overview, Appointments, Revenue and Utilization tabs.
- [ ] Step 3: Compare a headline number with diary/billing data.
- [ ] Step 4: Note any empty or error state.

**Expected results:**
- [ ] Each tab renders data without an error.
- [ ] Counts and currency are consistent with the diary and billing pages.
- [ ] Empty tabs, if any, show a clear message rather than a blank chart.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-49 — Staff and clinic management (clinic owner only)

**Purpose:** Checks authorized management surfaces without weakening access control.

**Priority:** High
**User role:** SUN-ADMIN (clinic owner)

**Preconditions:**
- Owner account available in a separate browser profile.

**Manual testing steps:**
- [ ] Step 1: Sign in as the Sunrise clinic owner.
- [ ] Step 2: Open Settings and inspect Team, Schedule, Booking and Services tabs.
- [ ] Step 3: As SUN-RECEP, try to open the same pages.
- [ ] Step 4: If making a change, use a reversible non-destructive edit and restore it.

**Expected results:**
- [ ] Owner can view and, where authorized, edit staff, schedules, booking rules and services.
- [ ] Receptionist cannot access Settings.
- [ ] Any test change is restored and recorded in your private notes.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-50 — Cross-clinic denial (separate sessions)

**Purpose:** The hard multi-tenant acceptance gate for a clinic-client demonstration.

**Priority:** Critical
**User role:** SUN-RECEP + LAK-ADMIN (two separate browser profiles)

**Preconditions:**
- Two profiles: one signed in to Sunrise, one to Lakeside. Note Sunrise resource identifiers from your Sunrise session.

**Manual testing steps:**
- [ ] Step 1: In the Lakeside profile, open Sunrise appointment, patient, queue, invoice, payment, receipt, report, availability and notification URLs using copied Sunrise resource IDs.
- [ ] Step 2: In the Sunrise profile, open Lakeside's clinic-scoped list pages by changing the clinic id in the URL.
- [ ] Step 3: Visit the public directory and both public clinic profiles in a signed-out profile.
- [ ] Step 4: Record response status and any leaked data.

**Expected results:**
- [ ] Every cross-clinic private request is denied with the generic not-found response; no other clinic's data is shown.
- [ ] Queue actions and availability writes on the other clinic are denied.
- [ ] Public directory and public clinic profiles remain accessible without membership.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-51 — Hard refresh on key routes

**Purpose:** Session restoration and fresh data after refresh.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Logged in with a stable session.

**Manual testing steps:**
- [ ] Step 1: Hard-refresh `/app`, `/app/appointments`, `/app/queue`, `/app/availability`, `/app/billing` and `/app/notifications` one after another.
- [ ] Step 2: Wait for each page to finish loading.
- [ ] Step 3: Compare values with the pre-refresh state.
- [ ] Step 4: Note any route that returns to login.

**Expected results:**
- [ ] The session is restored and the same route remains open.
- [ ] Appointment, queue, availability, payment and notification data match the pre-refresh state.
- [ ] No stale or duplicated values are shown.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-52 — Navigation after mutations

**Purpose:** Catches stale React-query/API cache issues.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Payments and queue actions from earlier cases are complete.

**Manual testing steps:**
- [ ] Step 1: After R-41, navigate away from the appointment and back.
- [ ] Step 2: Open Billing and check the payment history.
- [ ] Step 3: Return to the Live queue and the appointment diary.
- [ ] Step 4: Compare all views.

**Expected results:**
- [ ] Paid status and payment history are current in every view.
- [ ] No cached unpaid balance or stale queue state remains.
- [ ] All pages show the same appointment state.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-53 — Session expiry / API error

**Purpose:** Expired sessions must fail closed.

**Priority:** High
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Browser DevTools available; you may clear site cookies/tokens in the disposable environment.

**Manual testing steps:**
- [ ] Step 1: While on a data page, clear the session cookies/token via DevTools or wait for expiry if practical.
- [ ] Step 2: Click a control that loads data.
- [ ] Step 3: Observe the response and any redirect.
- [ ] Step 4: Sign in again and confirm data access returns.

**Expected results:**
- [ ] Expired session leads to a clear login redirect with the intended return path.
- [ ] No stale financial or patient data is rendered after expiry.
- [ ] After sign-in, pages load normally.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---

### R-54 — Console check

**Purpose:** Final runtime health check before a demonstration.

**Priority:** Medium
**User role:** SUN-RECEP (receptionist)

**Preconditions:**
- Browser DevTools console open.

**Manual testing steps:**
- [ ] Step 1: With the console open, repeat a login (R-01), a booking (R-10), a walk-in (R-14), a payment (R-39) and a receipt view (R-45).
- [ ] Step 2: Watch for red errors and unhandled exceptions.
- [ ] Step 3: Record any expected 401/403 responses that are handled by the UI.
- [ ] Step 4: Clear filters and leave the environment tidy.

**Expected results:**
- [ ] No uncaught JavaScript errors occur.
- [ ] Expected authentication/authorization 4xx responses produce user-facing feedback, not blank screens.
- [ ] The final state is stable after the sequence.

**Actual result — To be completed by the human tester:**
- Actual behaviour observed:
- Did the workflow work as expected?
- Error message, if any:
- Time/date tested:
- Browser/device:
- Account role used:

**Test outcome:**
- [ ] PASS
- [ ] FAIL
- [ ] PARTIAL
- [ ] BLOCKED
- [ ] NOT TESTED

**Screenshot/evidence references:**
- Screenshot filename:
- Additional evidence:
- Relevant URL or page:
- Notes:

**Human tester's personal opinion:**
- What did I feel while using this feature?
- 
- 
- Was it easy or confusing?
- 
- 
- Did anything feel unprofessional or unfinished?
- 
- 
- Did I encounter unnecessary steps?
- 
- 
- What would I improve?
- 
- 
- What additional feature or behaviour do I suggest?
- 
- 
- My overall opinion:
- 
- 

**Defects and improvement suggestions:**
- Problem observed:
- Expected improvement:
- Suggested priority: P0 / P1 / P2 / P3
- Additional comments:

**Retest section:**
- [ ] Retested after a fix.
- Retest date:
- Retest result:
- Remaining concerns:

---


## Additional recommended tests (NOT part of the original 54 cases)

These are suggestions only. They are **excluded from the dashboard counters above** and may be added to a future workbook version if the owner approves.

### REC-01 — Cross-clinic notification isolation via UI (recommended)
- Purpose: confirm a patient in one clinic cannot open another clinic's notification deep link.
- Role: SUN-PAT and LAK-PAT in separate profiles.
- Steps: copy a notification link from one profile; open it in the other; record the response.
- Expected: generic not-found or access denied; no notification content is disclosed.

### REC-02 — Tablet-width layout check (recommended)
- Purpose: check layout at ~768px width when a device/viewport tool is available.
- Role: ANON and SUN-RECEP.
- Steps: set viewport to 768px; inspect public booking, diary, queue, availability, billing and notifications.
- Expected: no horizontal overflow, clipped buttons or unusable forms.

### REC-03 — Print preview on a partial-payment receipt (recommended)
- Purpose: confirm partial-payment receipts print cleanly with multiple payment history rows.
- Role: SUN-RECEP.
- Steps: open a receipt from a partially/fully settled invoice; print-preview; inspect pages.
- Expected: receipt-only output; all payment history rows visible.

### REC-04 — Audible/visual loading feedback on slow network (recommended)
- Purpose: verify loading indicators are visible under throttling.
- Role: SUN-RECEP.
- Steps: enable network throttling; repeat diary, queue and payment submissions.
- Expected: spinners/loading states shown; duplicate submissions prevented.

### REC-05 — Receptionist sees restored doctor status after long idle (recommended)
- Purpose: verify polling/refresh updates operational status without manual reload.
- Role: SUN-DOC + SUN-RECEP.
- Steps: doctor restores availability; reception leaves Availability page open for several minutes.
- Expected: status updates to available without a stale delayed/unavailable badge.

---

# Human Tester — Overall Independent Assessment

> Complete this section after you have finished as many cases as you can. Write in your own words.

## 1. My overall experience using ClinicFlow




## 2. Features I liked most




## 3. Features I found confusing




## 4. Features that feel unfinished




## 5. Problems that frustrated me




## 6. Security concerns I noticed




## 7. UI/UX improvements I recommend




## 8. Features I believe are missing




## 9. Would I confidently demonstrate this prototype to a clinic owner? Why?




## 10. Would I trust this application with real patient data today? Why or why not?




## 11. My top 10 recommended improvements

1.
2.
3.
4.
5.
6.
7.
8.
9.
10.

## 12. My final honest opinion




## Final verdict (select exactly one)

- [ ] Suitable for internal testing.
- [ ] Suitable for controlled prototype demonstrations.
- [ ] Requires more work before client demonstrations.
- [ ] Not suitable for demonstrations.
- [ ] Not production-ready.

**Signed (tester name / date):**
