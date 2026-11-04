# PAYMENTS_REFUNDS_ANALYTICS_REVIEW

## Model
- Invoice: total_minor, currency, status (unpaid/partial/paid/refunded/partially_refunded/void). Items stored. Payments linked. 
- Payment: amount_minor, currency, method, status, receipt_number, reference, recorded_by_user_id, paid_at. Refunds linked.
- Refund: amount_minor, reason, status, created_by_user_id, refunded_at.
- Totals separated: invoice_out computes gross (via invoice_totals), refunded (sum of refunds), net = max(gross - refunded,0), balance = max(total_minor - net,0). Revenue report uses Payment amounts and Refund amounts separately; refunds not counted as revenue (net = collected - refunded).

## Idempotency
- No explicit idempotency key mechanism visible for payment/refund endpoints (unlike booking). Payments/refunds are recorded by staff actions; duplicate prevention relies on business rules (balance checks) and DB constraints not obvious from models. Gap noted.

## Webhooks
- No webhook endpoints found for payment gateways.

## Reports / reconciliation
- Reports filtered by clinic_id and use RLS context; revenue uses Payment.paid_at and Refund.refunded_at in clinic timezone. list_payments sums collected = gross - refunded over filtered set. Reconciliation possible via invoice totals and payment/refund sums.

## No sensitive storage
- No raw card details in models/schemas reviewed (only method, reference, receipt_number).

## Exports / access
- Billing/reports restricted to clinic_admin/receptionist via role checks and RLS. Cross-clinic impossible due to clinic_id filters and RLS.

## Gaps
- No payment idempotency keys/webhooks. Balance/refund validation exists but no explicit duplicate payment idempotency.
