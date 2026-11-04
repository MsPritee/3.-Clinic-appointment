# SAAS_ONBOARDING_SUBSCRIPTIONS_PLATFORM_REVIEW

## Clinic onboarding
- Platform API allows listing/inspecting clinics and updating status. No explicit clinic creation endpoint found in platform API reviewed (onboarding may be via CLI/seed or other flows). get_platform_admin requires platform admin. 
- No cross-tenant access creation observed.

## First admin
- Doctor creation flow creates user/membership; platform admin is separate (PlatformAdmin model). get_platform_admin checks via is_platform_admin using regular DB. Secure creation not visible in reviewed endpoints.

## Subscription states
- Clinic has status enum: ClinicStatus (active/suspended) based on model usage. No subscription/trial/past_due/cancelled fields found in Clinic model reviewed. Subscription states not implemented.

## Suspend/reactivate
- Platform can PATCH /platform/clinics/{clinic_id}/status to suspend/reactivate. On suspend, notifies active clinic admins. Audit logged. No data deletion on suspend. Tenant isolation remains via RLS/membership checks.

## Platform admin
- Heavily audited (write_audit on status changes). Minimal scope (list clinics, stats, status updates). Uses get_platform_admin dependency. Access controlled by PlatformAdmin table.

## Offboarding
- No export/deletion policy or endpoints found.

## Gaps
- No subscription management (trial/active/past_due/suspended/cancelled) - only clinic status (active/suspended)
- No explicit onboarding endpoint
- No offboarding/export/deletion flow
- Subscription logic not implemented
