# 03 — Actual Data-Flow Analysis

**Status convention for each flow:** VERIFIED (traced in source + test evidence), PARTIAL (some steps verified/incomplete), UNVERIFIED (insufficient evidence).

Mermaid source files are also stored under `docs/architecture-evolution/diagrams/`.

---

## 1. Actual current architecture (VERIFIED)

```mermaid
flowchart TB
  P[Patients] --> DIR[Public directory /]
  P --> SITE[Clinic booking /c/:slug]
  P --> STAND[External clinic site standalone=1]
  STAND --> SITE
  STAFF[Receptionist / Doctor] --> APP[/app/* SPA]
  OWNER[Clinic owner] --> APP
  PLAT[Platform admin] --> PLATFORM[/platform SPA]

  SITE --> PUB[/api/v1/public/*<br/>get_anonymous_request_db]
  DIR --> PUB
  APP --> AUTH[/api/v1/auth/*]
  APP --> TENANTAPI[/api/v1/clinics/{clinic_id}/*<br/>get_clinic_context + RLS session]
  PLATFORM --> PLATAPI[/api/v1/platform/*<br/>get_platform_db]

  PUB --> CORE[One modular FastAPI backend<br/>services: tenancy, availability, booking,<br/>billing, queue, reports, audit, notifications]
  AUTH --> CORE
  TENANTAPI --> CORE
  PLATAPI --> CORE

  CORE --> DB[(PostgreSQL<br/>single authoritative DB<br/>RLS clinic-only policies)]
  CORE --> OUTBOX[notification_outbox + worker]
  CORE --> AUDIT[audit_logs]

  DB -.->|tenant-scoped rows| CORE
  CORE -.->|public / staff / platform contracts| SITE
  CORE -.-> APP
  CORE -.-> PLATFORM
```

Differences from expected: separate staff/platform applications and three separately deployed APIs are realised as route groups in one SPA/one FastAPI app; standalone clinic sites are an embedding mode, not independent deployments.

## 2. Actual patient booking data flow (VERIFIED)

```mermaid
sequenceDiagram
  actor Patient
  participant W as Clinic website (/c/:slug)
  participant A as Public API (get_anonymous_request_db)
  participant S as Services (tenancy, patients, booking, availability)
  participant D as PostgreSQL (RLS + constraints)
  participant N as Outbox / notifications

  Patient->>W: Open /c/:slug
  W->>A: GET /public/clinics/:slug
  A->>D: app.public_clinic_profile(slug) [DEFINER], set clinic GUC
  D-->>A: public fields (branding, services, doctors)
  A-->>W: ClinicPublic
  W->>A: GET /public/clinics/:slug/availability
  A->>S: generate_slots(public=true)
  S->>D: schedules, exceptions, occupied appointments
  D-->>S: rows
  S-->>A: SlotOut[]
  A-->>W: AvailabilityResponse
  W->>A: POST /public/clinics/:slug/book (idempotency key)
  A->>S: get_public_clinic + phone validation + find_or_create_patient
  S->>D: INSERT patient (if new), create_booking
  D-->>S: appointment reference (23P01 -> SLOT_UNAVAILABLE)
  S->>D: invoice + item + status history + audit
  S->>N: patient email; staff in-app notification
  S->>D: COMMIT
  A-->>W: AppointmentOut (201) incl. patient/invoice/queue
  W-->>Patient: clinic-branded confirmation (reference)
```

Confirmed: DF-02…DF-05, idempotency (BK-01), slot rules (BK-02), invoice (BK-03), audit (part of BK-04). **Gap:** response includes patient/invoice/queue (SC-03 mismatch); `notify_staff` excludes doctors (BK-04 partial).

## 3. Appointment data flow: public website → staff dashboard (VERIFIED)

```mermaid
sequenceDiagram
  participant W as Clinic website
  participant DB as Central DB
  participant R as Reception app (/app/appointments)
  participant Doc as Doctor app (/app/queue)
  participant N as Notification centre

  W->>DB: create_booking (clinic_id from slug resolution)
  Note over W,DB: source=online, actor_user_id=NULL
  DB-->>N: notify_staff -> admin + receptionist in-app
  R->>DB: GET /clinics/{id}/appointments?date=...
  DB-->>R: clinic-scoped appointments (RLS + membership)
  R->>DB: POST status/check_in -> queue token
  DB-->>Doc: GET /clinics/{id}/queue (doctor own entries)
  Doc->>DB: queue call/start/done -> appointment status
  DB-->>N: queue_called notice to patient (if portal user)
```

Verified by source (`booking.py:770-846`, `notifications.py:463-535`, `queue.py:55-185`) and existing Req9/Req10 tests (not re-run here). Gap: doctors are not notified of the new booking itself.

## 4. Tenant resolution and DB access flow (VERIFIED)

```mermaid
sequenceDiagram
  actor Client
  participant FE as Frontend api.ts
  participant Dep as deps.py get_clinic_context
  participant DB as app.begin_request_context / resolve_clinic
  participant Handler as Route handler
  participant PG as PostgreSQL RLS

  Client->>FE: request /api/v1/clinics/{clinic_id}/...
  FE->>Dep: Bearer v2 token + cf_ctx cookie
  Dep->>DB: verify sid + ctx hash + nonce -> request_context ledger
  DB-->>Dep: identity OK
  Dep->>DB: active membership (user_id, clinic_id) check
  alt not a member / inactive / clinic suspended
    DB-->>Dep: no row
    Dep-->>FE: 404 generic NOT_FOUND (no context set)
  else member
    DB-->>Dep: membership row
    Dep->>PG: set_user_context + set_clinic_context (transaction-local)
    Dep->>Handler: ClinicContext
    Handler->>PG: SELECT/INSERT ... WHERE clinic_id = context.clinic_id
    PG-->>Handler: RLS-filtered rows
    Handler-->>FE: authorized clinic data
  end
```

**Partial:** RLS policies still use `app.current_clinic_id()`/`app.current_user_id()` GUCs; trusted getters and the ledger exist but no policy consumes them (TN-08/SC-08 mismatch). Doctor/patient own-data enforcement is application-layer only (TN-05/TN-06).

## 5. Payment flow (VERIFIED)

```mermaid
sequenceDiagram
  actor Recep as Receptionist
  participant UI as PaymentModal
  participant API as POST /clinics/{id}/invoices/{inv}/payments
  participant IDEM as idempotency_keys (reserve/complete)
  participant S as billing.record_payment (FOR UPDATE)
  participant DB as payments / invoices / audit / notifications

  Recep->>UI: amount, method, reference
  UI->>API: POST + Idempotency-Key (crypto.randomUUID)
  API->>IDEM: reserve(clinic scope, payment:<sha256>)
  alt replay
    IDEM-->>API: cached InvoiceOut + payment identity
    API-->>UI: original result (no second payment)
  else acquired
    API->>S: validate eligibility, lock invoice, balance check
    S->>DB: INSERT payment + receipt_number, recalc invoice
    S->>DB: audit payment.recorded, patient notice
    API->>IDEM: complete(response_json)
    DB-->>API: COMMIT (single transaction)
    API-->>UI: InvoiceOut + payment/receipt
  end
  UI->>API: GET receipt by payment_id
```

Gap: refunds use no idempotency and no row lock (BL-06); print rendering is broken in UI (separate defect, not data flow).

## 6. Patient tracking flow (PARTIAL)

```mermaid
sequenceDiagram
  actor Patient
  participant UI as Patient portal (/app/appointments, /app/notifications)
  participant API as Tenant API
  participant DB as PostgreSQL

  Patient->>UI: Sign in (patient role)
  UI->>API: GET /clinics/{id}/appointments
  API->>DB: WHERE patient_id = context.patient.id (app-layer) + RLS clinic
  DB-->>UI: own appointments only
  UI->>API: GET /notifications, GET /availability/patient-impacts
  API->>DB: user_id + clinic_id filters
  DB-->>UI: own notifications + timing impacts
```

**Partial:** expected `TRACK["Secure Appointment Tracking / Patient Verification"]` implies a verification flow; actual verification is the authenticated patient session. There is no anonymous "track by reference + patient verification" endpoint. Public confirmation displays the reference only in the immediate response (lost on refresh — separate UI defect).

## 7. Expected vs actual difference diagram (INFERRED from source)

```mermaid
flowchart LR
  subgraph EXPECTED[Expected]
    EW1[Clinic A Website] --> EPUB[Public Clinic API]
    EW2[Clinic B Website] --> EPUB
    ESTAF[Separate Staff App] --> ESTAFFAPI[Staff API]
    EPLAT[Platform Admin App] --> EADMIN[Admin API]
    EPUB --> ECORE[Core]
    ESTAFFAPI --> ECORE
    EADMIN --> ECORE
    ECORE --> EDB[(Single DB + RLS)]
  end
  subgraph ACTUAL[Actual]
    AW[One SPA: /c/:slug + standalone mode] --> APUB[public router]
    AAPP[One SPA: /app/* + /platform] --> ATENANT[clinics/{id} router]
    AAPP --> APLAT[platform router]
    APUB --> ACORE[One FastAPI app, shared services]
    ATENANT --> ACORE
    APLAT --> ACORE
    ACORE --> ADB[(Single DB + clinic-only RLS)]
  end
```

Key differences: separate apps → one SPA; separate API surfaces → route groups; independent websites → branded modes; target definer-based public write path → direct service writes under clinic GUC; trusted getters → GUC-based policies.
