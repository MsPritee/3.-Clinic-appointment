import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import hash_password
from app.models.catalog import Doctor, DoctorService, Service
from app.models.clinic import ClinicBranch, ClinicMembership, ClinicSettings
from app.models.enums import MembershipRole, MembershipStatus
from app.models.identity import User
from app.schemas.clinic import (
    BranchCreate,
    BranchOut,
    ClinicAdminOut,
    ClinicUpdate,
    MembershipOut,
    SettingsOut,
    SettingsUpdate,
    StaffCreate,
    StaffStatusUpdate,
)
from app.services.audit import write_audit
from app.services.auth import normalize_email
from app.services.availability import clinic_settings
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Clinic"])

admin_only = require_roles(MembershipRole.clinic_admin)
staff_view = require_roles(
    MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor
)


def _admin_only_with_rls():
    """Helper to create admin-only dependency with RLS context."""
    allowed = {MembershipRole.clinic_admin}
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


def _staff_view_with_rls():
    """Helper to create staff view dependency with RLS context."""
    allowed = {MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor}
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


admin_only_rls = _admin_only_with_rls()
staff_view_rls = _staff_view_with_rls()


def _validate_timezone(value: str | None) -> None:
    if value is None:
        return
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError("Unknown timezone. Use an IANA name like Asia/Kolkata.") from exc


def _settings_out(context: ClinicContext) -> SettingsOut:
    settings = clinic_settings(context.clinic)
    return SettingsOut(
        slot_granularity_minutes=settings.slot_granularity_minutes,
        min_notice_minutes=settings.min_notice_minutes,
        max_advance_days=settings.max_advance_days,
        buffer_before_minutes=settings.buffer_before_minutes,
        buffer_after_minutes=settings.buffer_after_minutes,
        cancellation_cutoff_minutes=settings.cancellation_cutoff_minutes,
        allow_public_booking=settings.allow_public_booking,
        opening_hours=settings.opening_hours,
    )


def _membership_out(db: Session, membership: ClinicMembership) -> MembershipOut:
    user = db.get(User, membership.user_id)
    if user is None:
        raise NotFoundError("Member not found.")
    return MembershipOut(
        id=membership.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=membership.role.value,
        status=membership.status.value,
        created_at=membership.created_at,
    )


@router.get("", response_model=ClinicAdminOut)
def get_clinic(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicAdminOut:
    clinic = context.clinic
    return ClinicAdminOut(
        id=clinic.id,
        name=clinic.name,
        slug=clinic.slug,
        timezone=clinic.timezone,
        currency=clinic.currency,
        status=clinic.status.value,
        phone=clinic.phone,
        email=clinic.email,
        address=clinic.address,
        about=clinic.about,
        brand_color=clinic.brand_color,
        opening_hours=clinic.settings.opening_hours if clinic.settings else None,
        created_at=clinic.created_at,
    )


@router.patch("", response_model=ClinicAdminOut)
def update_clinic(
    payload: ClinicUpdate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ClinicAdminOut:
    clinic = context.clinic
    data = payload.model_dump(exclude_unset=True)
    if "timezone" in data:
        _validate_timezone(data["timezone"])
    if "currency" in data and data["currency"]:
        data["currency"] = data["currency"].upper()
    for field, value in data.items():
        setattr(clinic, field, value)
    write_audit(
        db,
        clinic_id=clinic.id,
        actor_user_id=context.user_id,
        action="clinic.updated",
        resource_type="clinic",
        resource_id=clinic.id,
        meta={"fields": sorted(data.keys())},
    )
    db.commit()
    return get_clinic(context)


@router.get("/settings", response_model=SettingsOut)
def get_settings(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> SettingsOut:
    return _settings_out(context)


@router.put("/settings", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> SettingsOut:
    settings = context.clinic.settings
    if settings is None:
        settings = ClinicSettings(clinic_id=context.clinic_id)
        db.add(settings)
        db.flush()
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if value is not None:
            setattr(settings, field, value)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="clinic.settings_updated",
        resource_type="clinic_settings",
        resource_id=settings.id,
        meta={"fields": sorted(data.keys())},
    )
    db.commit()
    db.refresh(settings)
    context.clinic.settings = settings
    return _settings_out(context)


@router.get("/branches", response_model=list[BranchOut])
def list_branches(
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> list[BranchOut]:
    rows = (
        db.execute(
            select(ClinicBranch)
            .where(ClinicBranch.clinic_id == context.clinic_id)
            .order_by(ClinicBranch.name)
        )
        .scalars()
        .all()
    )
    return [BranchOut.model_validate(row) for row in rows]


@router.post("/branches", response_model=BranchOut, status_code=status.HTTP_201_CREATED)
def create_branch(
    payload: BranchCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> BranchOut:
    _validate_timezone(payload.timezone)
    branch = ClinicBranch(
        clinic_id=context.clinic_id,
        name=payload.name.strip(),
        address=payload.address,
        phone=payload.phone,
        timezone=payload.timezone,
    )
    db.add(branch)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("BRANCH_EXISTS", "A branch with this name already exists.") from exc
    db.refresh(branch)
    return BranchOut.model_validate(branch)


@router.get("/memberships", response_model=list[MembershipOut])
def list_memberships(
    context: ClinicContext = Depends(staff_view_rls), db: Session = Depends(get_db_with_rls_context)
) -> list[MembershipOut]:
    memberships = (
        db.execute(
            select(ClinicMembership)
            .where(
                ClinicMembership.clinic_id == context.clinic_id,
                ClinicMembership.role != MembershipRole.patient,
            )
            .order_by(ClinicMembership.created_at)
        )
        .scalars()
        .all()
    )
    return [_membership_out(db, membership) for membership in memberships]


@router.post("/staff", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> MembershipOut:
    email = normalize_email(payload.email)
    role = MembershipRole(payload.role)
    if role == MembershipRole.doctor and not payload.specialty:
        raise ValidationError("Specialty is required for a doctor account.")
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            is_verified=True,
        )
        db.add(user)
        db.flush()
    existing = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == context.clinic_id,
            ClinicMembership.user_id == user.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("MEMBERSHIP_EXISTS", "This person is already part of the clinic.")
    membership = ClinicMembership(
        clinic_id=context.clinic_id,
        user_id=user.id,
        role=role,
        status=MembershipStatus.active,
    )
    db.add(membership)
    db.flush()
    if role == MembershipRole.doctor:
        doctor = Doctor(
            clinic_id=context.clinic_id,
            user_id=user.id,
            display_name=payload.full_name.strip(),
            specialty=payload.specialty or "General Medicine",
            qualifications=payload.qualifications,
            bio=payload.bio,
            registration_no=payload.registration_no,
            is_active=True,
        )
        db.add(doctor)
        db.flush()
        _assign_services(db, context.clinic_id, doctor, payload.service_ids)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="staff.created",
        resource_type="membership",
        resource_id=membership.id,
        meta={"email": email, "role": role.value},
    )
    db.commit()
    return _membership_out(db, membership)


def _assign_services(
    db: Session, clinic_id: uuid.UUID, doctor: Doctor, service_ids: list[uuid.UUID]
) -> None:
    if not service_ids:
        return
    valid = set(
        db.execute(
            select(Service.id).where(Service.clinic_id == clinic_id, Service.id.in_(service_ids))
        )
        .scalars()
        .all()
    )
    for service_id in dict.fromkeys(service_ids):
        if service_id not in valid:
            continue
        db.add(
            DoctorService(
                clinic_id=clinic_id,
                doctor_id=doctor.id,
                service_id=service_id,
            )
        )


@router.patch("/memberships/{membership_id}", response_model=MembershipOut)
def update_membership_status(
    membership_id: uuid.UUID,
    payload: StaffStatusUpdate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> MembershipOut:
    membership = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.id == membership_id,
            ClinicMembership.clinic_id == context.clinic_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise NotFoundError("Membership not found.")
    if membership.role == MembershipRole.patient:
        raise ValidationError("Patient memberships are managed through patient records.")
    if membership.user_id == context.user_id and payload.status == "inactive":
        raise ValidationError("You cannot deactivate your own account.")
    if membership.role == MembershipRole.clinic_admin and payload.status == "inactive":
        active_admins = int(
            db.execute(
                select(func.count(ClinicMembership.id)).where(
                    ClinicMembership.clinic_id == context.clinic_id,
                    ClinicMembership.role == MembershipRole.clinic_admin,
                    ClinicMembership.status == MembershipStatus.active,
                )
            ).scalar_one()
        )
        if active_admins <= 1:
            raise ConflictError(
                "LAST_ADMIN", "A clinic needs at least one active clinic administrator."
            )
    membership.status = MembershipStatus(payload.status)
    if membership.role == MembershipRole.doctor:
        doctor = db.execute(
            select(Doctor).where(
                Doctor.clinic_id == context.clinic_id, Doctor.user_id == membership.user_id
            )
        ).scalar_one_or_none()
        if doctor is not None:
            doctor.is_active = membership.status == MembershipStatus.active
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="membership.status_changed",
        resource_type="membership",
        resource_id=membership.id,
        meta={"status": membership.status.value},
    )
    db.commit()
    return _membership_out(db, membership)
