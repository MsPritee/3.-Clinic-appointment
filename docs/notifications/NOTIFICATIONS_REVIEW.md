# NOTIFICATIONS_REVIEW

## Abstraction
- Provider-agnostic: EmailSender interface (send) with FileEmailSender (dev) and ConsoleEmailSender; get_email_sender() returns FileEmailSender. Outbox pattern decouples enqueue from send. No WhatsApp/SMS provider implemented yet - only email/in-app notifications.

## Approval first
- No paid provider integrated; uses file/console sink. No provider credentials/keys referenced.

## Templates
- Minimal safe data: patient name, appointment reference/time/doctor, clinic name, receipt number/amount. No diagnoses/medical details. Dedupe keys used.

## Resilience
- Notifications enqueued via outbox; process_outbox retries with backoff (exponential up to 30min, max 5 attempts) on failure, marks failed after max attempts. Booking/other flows enqueue and don't fail if outbox processing fails (notifications added to session, committed separately; outbox processing is separate worker). In-app notifications (notify_user/notify_staff) added to session and committed with main transaction in calling code paths - failures could affect transaction, but generally notifications are added and committed; need to check. Also outbox uses on_conflict_do_nothing for idempotency.

## Idempotent jobs
- Outbox uses dedupe_key with unique constraint/index and on_conflict_do_nothing. process_outbox processes pending only. Reminders use dedupe_key per appointment.

## Delivery tracking
- NotificationOutbox has status (pending/sent/failed), attempts, last_error, sent_at, scheduled_at. Notifications (in-app) stored in DB with read/unread status implied by model.

## No PII overexposure
- Minimal fields in templates. Email content controlled.

## Gaps
- WhatsApp/SMS not implemented (only email + in-app). No provider abstraction for SMS/WhatsApp yet.
