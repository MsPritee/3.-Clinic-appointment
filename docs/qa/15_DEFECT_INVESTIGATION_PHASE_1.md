# ClinicFlow — Defect Investigation Phase 1 (Audit Only)

**Document ID:** CF-DI-001
**Version:** 1.0
**Phase:** Investigation only — **no fixes implemented**
**Investigator:** AI QA agent (audit mode)
**Date:** 2026-11-16
**Source report:** `docs/qa/13_AI_AGENT_INDEPENDENT_MANUAL_TEST_REPORT.md` (16 Nov 2026)
**Master checklist:** `docs/qa/14_HUMAN_MANUAL_TESTING_WORKBOOK.md` (R-01…R-54)

> Evidence labels used throughout:
> - **[OBSERVED]** — direct browser observation during this investigation or the source report's recorded browser run.
> - **[SOURCE]** — verified by reading current source files (no execution).
> - **[AUTOMATED]** — result of an automated test run (none were executed in this phase; references only).
> - **[INFERENCE]** — reasoned conclusion not independently isolated; explicitly flagged as such.

---

## 1. Investigation scope and environment

- Scope: DEF-001 (receipt printing, P1), DEF-004 (public booking validation feedback, P2), and reconciliation of the independent report's R-01…R-54 status counts.
- Environment inspected: repository `CA v1`; frontend at `http://localhost:5175` (Vite demo config), backend at `http://127.0.0.1:8010` (development, disposable DB `127.0.0.1:55432/clinicflow_rls_test`).
- No production infrastructure or non-disposable DB accessed. No destructive DB operation. No test run that recreates the DB (`pytest`) was executed.
- Browser capability: desktop browser tools available; Playwright `browse` session was **offline** at the start of this phase. A limited re-reproduction of DEF-004 was performed through the desktop browser (DOM text and network capture; screenshot API was unavailable because the tab was not visibly focused — no screenshot was fabricated).
- Prohibited actions honoured: no code/style edits, no Git mutating commands, no test modification, no security-control weakening.

---

## 2. Initial and final Git preservation report

| Check | Initial | Final |
|---|---|---|
| Branch | `main` | `main` |
| HEAD | `6bb269f first commit` | `6bb269f first commit` |
| Dirty entries | 126 | 127 (only this new document added) |
| Staged changes | none | none |

All 126 pre-existing modified/untracked files (M1–M4, Req9/Req10, security migrations, billing/availability/notifications work, `docs/qa/` workbook and AI report, temporary demo config `frontend/vite.config.demo.mjs`, probe artefacts) are present and untouched. No reset/clean/stash/checkout/commit/push/deployment.

---

## 3. DEF-001 — reproduction and root-cause analysis

### 3.1 Reproduction evidence
- **[OBSERVED — source report]** Print media emulation on the receipt modal produced `evidence/R-46_receipt_print_media.png`: a large blank area above the receipt; receipt displaced to roughly the middle of the captured page; content cut off after the payment block; invoice summary/balance and lower card borders absent. On-screen receipt display was correct.
- **[OBSERVED — source report]** Print isolation partly worked: only 42 of 660 DOM elements were `visibility: visible`; no `nav`/`aside`/`header` was visible. Therefore `body * {visibility:hidden}` + `#receipt-print * {visibility:visible}` is functioning.

### 3.2 Entry point to printable component — **[SOURCE]**
`frontend/src/pages/app/Appointments.tsx`:
- `ReceiptModal` (line 1042) fetches `GET /clinics/{id}/payments/{paymentId}/receipt` (1045).
- Print button calls `window.print()` (1059).
- Printable container is `<div id="receipt-print" className="print-area space-y-4 text-sm">` (1066), containing clinic header, patient/appointment block, payment block, and invoice summary with totals/balance.

### 3.3 Ancestor chain — **[SOURCE]**
`frontend/src/components/ui/index.tsx` `Modal` (115–179) renders through `createPortal(..., document.body)`:
1. `div.fixed.inset-0.z-50.flex.items-end.justify-center.p-0.sm:items-center.sm:p-6` — **position: fixed**, full viewport, flex centering (`sm:items-center`).
2. `div[role=dialog].relative.z-10.max-h-[92vh].w-full.overflow-y-auto...` — **position: relative**, **max-height: 92vh**, **overflow-y: auto**.
3. `div.px-5.py-4` — static wrapper around children.
4. `#receipt-print`.

### 3.4 Print CSS — **[SOURCE]**
`frontend/src/index.css` lines 81–111:
- `body * { visibility: hidden !important }` (90–92)
- `#receipt-print, #receipt-print * { visibility: visible !important }` (93–96)
- `#receipt-print { position: absolute !important; inset: 0 auto auto 0 !important; width: 100% !important; ... }` (97–107)
- `@page { margin: 14mm }` (108–110)

### 3.5 Root cause (verified against source + observed screenshot)
Two interacting CSS facts, **not** the visibility/isolation rules:

1. **Wrong containing block / displacement.** `position: absolute` resolves against the nearest positioned ancestor. That is the dialog (`position: relative` from `relative` in its class list), **not** the printed page. `inset: 0 auto auto 0` therefore places the receipt at the dialog's top-left. Because the dialog is vertically centred inside a `fixed inset-0 flex … sm:items-center` overlay, its top sits around the middle of the printed page — producing the large blank area above the receipt. **[SOURCE + OBSERVED]**
2. **Clipping.** The same dialog has `max-h-[92vh]` and `overflow-y: auto`. An absolutely positioned descendant whose containing block is that dialog is clipped by it. The receipt (header + patient + payment + summary) is taller than the constrained dialog height, so content after the payment block is cut off. **[SOURCE + OBSERVED]**
3. **Aggravating factors.** `width: 100%` resolves to the dialog's content box (`sm:max-w-3xl`), not the paper width, causing extra wrapping and a taller receipt; `visibility: hidden` on non-receipt elements still occupies layout, so the fixed overlay/dialog continues to define page geometry. **[SOURCE]**
4. **Hypothesis not isolated.** `Modal`'s effect sets `document.body.style.overflow = 'hidden'` while open (index.tsx 138); the print CSS does not reset `html/body` overflow or height. This may add clipping in some browsers, but I did not isolate it. **[INFERENCE — unverified]**

### 3.6 Other print surfaces — **[SOURCE + INFERENCE]**
`frontend/src/pages/app/Billing.tsx` has a second print button (`window.print()`, line 228) inside an invoice `Drawer`, with its own `<div className="print-area …">` (245). The print CSS makes **only `#receipt-print`** visible; therefore, under `body * {visibility:hidden}`, Billing's `.print-area` is hidden. **Predicted result: blank printed page for the invoice print button.** This was not browser-verified in this phase (no invoice drawer print-media capture), so it is a high-confidence source-based inference, not an observation. No other `window.print` / `print-area` / `@media print` occurrences exist in `frontend/src` (full recursive scan performed).

### 3.7 Scope conclusion
DEF-001 is a **frontend print CSS/layout defect**, not a data or API defect. The receipt data is complete in the API response and on-screen DOM. It affects both the receipt modal (observed) and likely the Billing invoice print view (inferred).

---

## 4. DEF-001 — affected files and proposed minimal fix

**Files to modify later (not modified now):**
- `frontend/src/index.css` — print block (lines 81–111).
- `frontend/src/pages/app/Appointments.tsx` — `#receipt-print` container (line 1066), only if a wrapper/id adjustment is needed.
- `frontend/src/pages/app/Billing.tsx` — invoice `.print-area` container (line 245), to give it a print id/class covered by the same rules.

**Smallest safe approach (proposal, not implemented):**
1. Do **not** use `position: absolute` against a positioned modal ancestor. Prefer a print stylesheet that neutralises the overlay/dialog:
   - `.fixed, .relative` wrappers involved in modals/drawers: `position: static !important; inset: auto !important; max-height: none !important; height: auto !important; overflow: visible !important; transform: none !important;`
   - `html, body { overflow: visible !important; height: auto !important; }` (addresses the unverified body-overflow hypothesis).
2. Keep the visibility isolation but apply it to a **shared** print selector, e.g. `#receipt-print, #invoice-print` (and their descendants), so both print surfaces are covered.
3. Remove `position:absolute/inset/width:100%` from the print container; let normal document flow position it at the top of the page. Keep `print-color-adjust: exact`, `@page { margin: 14mm }`, and `.no-print { display:none }`.
4. Verify with real browser print preview / PDF output (not only `fullPage` screenshot of print-media emulation) at desktop and mobile viewports, and for both receipt and invoice print buttons.

**On-screen impact:** none expected if changes are confined to `@media print` plus adding a print id/class to the Billing container. Do not change the receipt's screen layout, fields, or modal behaviour.

---

## 5. DEF-004 — reproduction and root-cause analysis

### 5.1 Original report claim
The source report stated that a public-booking API validation failure (HTTP 422) produced no useful frontend error message. **[OBSERVED in source report]**

### 5.2 Re-investigation — **[OBSERVED in this phase, direct browser]**
I re-ran the public booking flow on the disposable app with an invalid reserved-domain email and captured the DOM immediately (1.2 s) after submit:
- Toast text found: **"Booking failed — Please check the highlighted fields."**
- Network capture: `POST /api/v1/public/clinics/sunrise/book` → 422 with body `{"error":{"code":"VALIDATION_ERROR","message":"Please check the highlighted fields.","details":{"fields":[{"type":"value_error","loc":["body","email"],…}]}}}`.
- No booking was created (422).

**Conclusion: the original DEF-004 observation is a false positive as written.** A toast **is** displayed. The source report missed it because (a) the toast is transient (`5.2 s`, `toast.tsx:25`) and rendered in a fixed bottom-right portal, and (b) the report searched for words such as "not available"/"choose" that do not occur in the actual message. **[OBSERVED + SOURCE]**

### 5.3 Genuine residual usability weakness — **[SOURCE + OBSERVED]**
- Backend returns field-specific `details.fields[].loc` (e.g. `["body","email"]`), but the frontend `onError` uses only `errorMessage(error)` → the generic backend message "Please check the highlighted fields." (ClinicBooking.tsx 109–111).
- **No field is actually highlighted**: inline `formError` (lines 436–440) is only set by local client checks for name/phone (117–118). Server-side field details are never mapped to inputs. The message therefore refers to something that does not exist.
- Feedback is toast-only and ephemeral; after 5.2 s the user has no persistent indication of what to correct.
- Other booking steps handle errors more clearly: `availabilityQuery.error` renders `errorMessage(...)` inline (341–343), clinic load failure renders `ErrorState` (130+). So the weakness is local to the submit handler's error mapping. **[SOURCE]**

### 5.4 Response-handling audit — **[SOURCE]**
- `frontend/src/lib/api.ts` `request()` (80–126): parses `{error}` payload, throws `ApiError(status, payload)` (111–120); `ApiError` (9–21) exposes `status`, `code`, `details`, and uses `payload.message` as its message. All statuses (400/401/409/422/429/5xx) and network rejections reach `onError` uniformly; 401 triggers a single refresh retry. Nothing is silently swallowed.
- `errorMessage()` (`lib/error.ts`) returns `ApiError.message` verbatim — safe: the backend message is a generic, non-sensitive string; raw `details.fields[].input` values are **not** surfaced.
- Backend validation is intact: `PublicBookingRequest` (`backend/app/schemas/appointment.py:79–87`) enforces `patient_name` length 2–160, `phone` 6–32, `EmailStr`, and the `RequestValidationError` handler (`backend/app/main.py:119–130`) returns the 422 structure above. No validation was weakened or bypassed in this investigation. **[SOURCE]**

### 5.5 Corrected classification
Reframe DEF-004 as a **P3 usability refinement**: "server-side booking validation details are not mapped to form fields; the user sees a transient generic toast referring to non-existent highlighted fields." Not a missing-error defect, not a security issue.

---

## 6. DEF-004 — affected files and proposed minimal fix

**Files to modify later:**
- `frontend/src/pages/public/ClinicBooking.tsx` — `bookMutation.onError` (109–111), local `formError` state (45), form error paragraph (436–440), optionally input elements in the details form.
- No backend changes required or recommended.

**Proposed approach:**
1. In `onError`, if `error instanceof ApiError && error.status === 422`, inspect `error.details?.fields` and map known safe field names (`email`, `phone`, `patient_name`, `start_at`) to a short, curated, user-facing message per field; set a persistent inline error (reuse/extend `formError`) near the relevant input.
2. For 409 (slot taken/unavailable) and 429, show a curated inline message (e.g. "That time was just booked — please choose another slot.") and consider refreshing the slot list.
3. Keep the toast for unexpected errors, but make it descriptive and keep the backend's generic message as fallback. Do **not** render raw `details.fields[].input` values or internal exception text.
4. Leave `PublicBookingRequest`, the validation handler, and idempotency behaviour untouched.

---

## 7. QA report count reconciliation

Case-level statuses extracted directly from all 54 rows of `docs/qa/13_AI_AGENT_INDEPENDENT_MANUAL_TEST_REPORT.md`, Section 5:

- **PASS (25):** R-01, R-02, R-03, R-04, R-05, R-06, R-14, R-16, R-17, R-18, R-19, R-20, R-21, R-22, R-29, R-31, R-35, R-36, R-38, R-40, R-41, R-45, R-49, R-50, R-51.
- **FAIL (1):** R-46.
- **PARTIAL (9):** R-12, R-13, R-27, R-30, R-33, R-42, R-47, R-52, R-54.
- **NOT TESTED (19):** R-07, R-08, R-09, R-10, R-11, R-15, R-23, R-24, R-25, R-26, R-28, R-32, R-34, R-37, R-39, R-43, R-44, R-48, R-53.

**Recalculated totals: 25 + 1 + 9 + 19 = 54.** No case missing, no duplicate IDs.

**Discrepancy:** the report's summary (Section 1 and the Section 23 verdict table) says **28 PASS / 6 PARTIAL / 1 FAIL / 19 NOT TESTED**, while the case-level table and Section 22 both contain **9 PARTIAL** cases (the same nine listed above). The case-level results are internally consistent; the summary arithmetic is stale.

**Required correction (not applied — do not silently edit the original report):** change summary counts in `13_AI_AGENT_INDEPENDENT_MANUAL_TEST_REPORT.md` Sections 1 and 23 from `PASS 28 / PARTIAL 6` to **`PASS 25 / PARTIAL 9`**, leaving FAIL 1 and NOT TESTED 19 unchanged. Optionally note that R-33 used a 15-minute delay rather than the checklist's 30 minutes, which is why it is PARTIAL.

---

## 8. Existing regression-test coverage

- **[AUTOMATED — existing files, not executed in this phase]**
  - Public booking: `backend/tests/test_public_booking_workflow.py` (creation/reference, reception visibility, cross-tenant invisibility, patient role denial) and `backend/tests/test_booking_idempotency.py::test_public_booking_replay_is_idempotent`.
  - Backend validation shape: `backend/app/main.py` handler; `backend/tests/test_api.py` covers generic API flows; no dedicated test found that asserts the 422 `details.fields` shape for public booking.
  - Receipts: `backend/tests/test_billing_workflow.py` (receipt retrieval, authorization, idempotent replay receipt identity, cross-clinic denial).
  - Tenant isolation: `test_req9_*`, `test_req10_*`, `test_rls_*`.
- **Frontend:** `frontend/package.json` has only `lint` and `build` scripts — **no frontend unit/e2e test framework and no print-layout test**. Lint/build would not catch either defect (both are runtime/CSS/behavioural).

---

## 9. Missing tests to add during remediation

After owner approval, add:
1. **Print regression (browser/E2E)**: open receipt modal → `emulateMedia({media:'print'})` → assert the print container is visible, its full text (including totals/balance) is present, no dashboard/nav/button text is visible, and the container's bounding box is not clipped by an ancestor with `overflow: auto`/`max-height`. Repeat for the Billing invoice Drawer print button.
2. **Public booking error mapping (frontend)**: submit with invalid email → assert a persistent inline message containing a curated field hint, and that raw backend `input` values/internal codes are not rendered.
3. **Backend 422 contract test**: assert `POST /public/clinics/{slug}/book` with invalid email returns `{"error":{"code":"VALIDATION_ERROR","details":{"fields":[...]}}}` with `loc` ending in `email` — protects the contract the UI maps against.
4. **Cross-clinic print/data check**: ensure the print container never renders another clinic's data (existing tenant tests cover API, not printed DOM).

Do not add tests that drop/recreate the DB outside the established disposable sequence; run sequentially.

---

## 10. Security and tenant-isolation impact assessment

- **DEF-001 fix:** CSS-only. No auth/authorization/RLS change. Ensure print isolation remains (no app shell/nav or other patient data in print output) — current isolation works and must be preserved. Low security risk.
- **DEF-004 fix:** frontend error mapping only. Do not surface `details.fields[].input` values (could echo user-supplied strings), internal exception text, or codes beyond a curated set. Backend validation (`EmailStr`, lengths), idempotency, and role/public-route rules remain untouched. Low security risk if the curated messages are used; medium if raw details are rendered.
- **Tenant isolation:** neither fix touches clinic scoping. Existing Req9 generic-404 behaviour and the tenancy/RLS stack are unaffected by the proposed changes.
- **Note:** no security test was executed in this investigation phase; the tenant evidence cited is from the prior independent report's actual API probes and is labelled as such, not as a new result.

---

## 11. Risk assessment and implementation order

| Item | Risk if unfixed | Risk of fix | Priority |
|---|---|---|---|
| DEF-001 receipt print | Client-visible clipped financial document; demonstration embarrassment; missing balance info | Low (CSS confined to `@media print`) | **P1 — fix first** |
| Billing invoice print (same CSS) | Blank printed invoice | Low | P1 (bundle with DEF-001) |
| DEF-004 residual UX | Confusing transient message; extra support burden | Low–medium (ensure no sensitive detail leakage) | P3 |
| Report count correction | Misleading QA metrics for owner | None (documentation only) | P2 (admin) |

Recommended order: (1) correct report counts; (2) fix print CSS + Billing print id and verify with real print preview; (3) refine booking error mapping; (4) add the four tests above; (5) full lint/build and sequential regression run.

---

## 12. Exact remediation plan (proposal only — awaiting approval)

1. `frontend/src/index.css`: rewrite only the `@media print` block — remove `position:absolute/inset/width` from the print container; neutralise modal/drawer positioning and overflow in print; reset `html, body` overflow/height; extend visibility to `#receipt-print, #invoice-print` and descendants; keep `.no-print`, `@page margin`, colour adjustment.
2. `frontend/src/pages/app/Billing.tsx`: add `id="invoice-print"` (or equivalent) to the invoice `.print-area` div at line 245.
3. `frontend/src/pages/app/Appointments.tsx`: no functional change expected; remove/keep `id="receipt-print"` as required by the new CSS.
4. `frontend/src/pages/public/ClinicBooking.tsx`: map 422 `details.fields` to curated inline messages; keep toast for other errors; do not render raw inputs.
5. Add tests listed in Section 9; run `npm run lint`, `npm run build`, and the relevant sequential backend suites against the disposable DB.
6. Re-run the two affected browser scenarios and capture real screenshots/print preview before closing the defects.

---

## 13. Evidence and limitations

- **Evidence available:** `evidence/R-46_receipt_print_media.png` (print-media screenshot from the prior browser run), source files listed above, DOM-captured toast text from this phase's re-reproduction, network 422 body from this phase.
- **Screenshot limitation in this phase:** the desktop browser screenshot API requires a visibly focused desktop window; it was unavailable, so **no new screenshot was created** in this investigation. I did not fabricate one.
- **Print limitation:** the existing evidence is `page.emulateMedia({media:'print'})` plus a full-page screenshot — it applies the print stylesheet but does not reproduce real pagination/print-dialog behaviour. Real print preview/PDF verification is still required after the fix.
- **Not executed:** no tests, no DB migration, no code changes. Hypotheses about `body overflow:hidden` and Billing invoice blank-page are explicitly labelled inference/source-based.

---

## 14. Final owner approval gate

**STOP — no fix has been implemented.** This document is a verified diagnosis and a minimal remediation plan. Explicit owner approval is required before modifying any application code. Open questions for the owner:
1. Approve bundling the Billing invoice print fix with DEF-001 (recommended)?
2. Approve reclassifying DEF-004 as a P3 usability refinement (recommended, based on direct re-observation)?
3. Approve adding a frontend test runner/e2e harness for the print regression, or prefer manual print-preview verification only?
4. Approve the documentation-only correction of the AI report's summary counts (25 PASS / 9 PARTIAL)?
