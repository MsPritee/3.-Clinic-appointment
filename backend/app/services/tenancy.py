import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload

from app.core.errors import NotFoundError
from app.db.session import (
    TRUSTED_CONTEXT_KEY,
    set_clinic_context,
    set_trusted_clinic_context,
)
from app.models.catalog import Doctor, Patient
from app.models.clinic import Clinic, ClinicMembership, ClinicSettings
from app.models.enums import ClinicStatus, MembershipRole, MembershipStatus
from app.models.identity import User
from app.schemas.auth import ClinicAccess

logger = logging.getLogger(__name__)


@dataclass
class ClinicContext:
    user: User
    clinic: Clinic
    role: MembershipRole
    membership: ClinicMembership
    doctor: Doctor | None = None
    patient: Patient | None = None

    @property
    def user_id(self) -> uuid.UUID:
        return self.user.id

    @property
    def clinic_id(self) -> uuid.UUID:
        return self.clinic.id

    @property
    def timezone(self) -> str:
        return self.clinic.timezone

    @property
    def is_staff(self) -> bool:
        return self.role in {
            MembershipRole.clinic_admin,
            MembershipRole.receptionist,
            MembershipRole.doctor,
        }


@dataclass
class PublicClinic:
    """Read-only public clinic view returned by ``app.public_clinic_profile``.

    It deliberately is not an ORM ``Clinic`` instance: an anonymous caller has
    no membership, so the ``clinics`` RLS policy must not be the source of this
    row. ``settings`` is loaded after clinic context is applied.
    """

    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str
    phone: str | None
    email: str | None
    address: str | None
    about: str | None
    brand_color: str
    status: ClinicStatus
    opening_hours: str | None = None
    settings: ClinicSettings | None = None


def is_platform_admin(db: Session, user_id: uuid.UUID | None = None) -> bool:
    """Return whether the current context user is a platform admin.

    Identity comes from ``app.current_user_id`` (set from the verified token);
    the ``user_id`` argument is accepted only for call-site compatibility and is
    never used to select the row.
    """
    return bool(db.execute(text("SELECT app.is_platform_admin()")).scalar())


def get_clinic_by_slug(db: Session, slug: str) -> Clinic:
    clinic = db.execute(select(Clinic).where(Clinic.slug == slug)).scalar_one_or_none()
    if clinic is None:
        raise NotFoundError("Clinic not found.")
    return clinic


def get_public_clinic(db: Session, slug: str) -> PublicClinic:
    """Resolve an active clinic through F10b, then scope the request to it.

    The function returns only active clinics and public columns, so a suspended
    or unknown slug is indistinguishable from a missing one. Only after the
    active clinic is resolved is ``app.current_clinic_id`` set, which lets the
    handler read the public child rows (branches, services, doctors) under the
    existing tenant policies.
    """
    row = (
        db.execute(
            text("SELECT * FROM app.public_clinic_profile(:slug)"), {"slug": slug}
        )
        .mappings()
        .first()
    )
    if row is None:
        raise NotFoundError("Clinic not found.")

    set_clinic_context(db, row["id"])
    settings = db.execute(
        select(ClinicSettings).where(ClinicSettings.clinic_id == row["id"])
    ).scalar_one_or_none()

    return PublicClinic(
        id=row["id"],
        name=row["name"],
        slug=row["slug"],
        timezone=row["timezone"],
        currency=row["currency"],
        phone=row["phone"],
        email=row["email"],
        address=row["address"],
        about=row["about"],
        brand_color=row["brand_color"],
        status=ClinicStatus.active,
        opening_hours=settings.opening_hours if settings is not None else None,
        settings=settings,
    )


def _clinic_resolution_not_found(
    user_id: uuid.UUID, clinic_id: uuid.UUID, reason: str
) -> NotFoundError:
    # Internal diagnostic only; client response is intentionally generic and
    # indistinguishable for nonexistent/unauthorized clinic contexts.
    logger.info(
        "clinic_context_resolution_denied",
        extra={"user_id": str(user_id), "clinic_id": str(clinic_id), "reason": reason},
    )
    return NotFoundError()


def resolve_clinic(
    db: Session, user: User, clinic_id: uuid.UUID, *, allow_suspended: bool = False
) -> ClinicContext:
    membership = db.execute(
        select(ClinicMembership)
        .options(joinedload(ClinicMembership.clinic))
        .where(
            ClinicMembership.user_id == user.id,
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == MembershipStatus.active,
        )
    ).scalar_one_or_none()
    if membership is None:
        # Covers nonexistent clinic, non-member, or inactive/revoked membership
        # without revealing which condition applied.
        raise _clinic_resolution_not_found(user.id, clinic_id, "membership_unavailable")

    clinic = membership.clinic
    # Apply clinic context for validation against RLS-protected rows, but clear it
    # on any failure so no trusted tenant context remains for an unvalidated
    # membership/context.
    set_clinic_context(db, clinic.id)

    if clinic.status != ClinicStatus.active and not allow_suspended:
        set_clinic_context(db, None)
        raise _clinic_resolution_not_found(user.id, clinic_id, "clinic_unavailable")

    doctor = None
    patient = None
    if membership.role == MembershipRole.doctor:
        doctor = db.execute(
            select(Doctor).where(
                Doctor.clinic_id == clinic.id, Doctor.user_id == user.id, Doctor.is_active.is_(True)
            )
        ).scalar_one_or_none()
        if doctor is None:
            set_clinic_context(db, None)
            raise _clinic_resolution_not_found(user.id, clinic_id, "doctor_profile_unavailable")
    if membership.role == MembershipRole.patient:
        patient = db.execute(
            select(Patient).where(
                Patient.clinic_id == clinic.id,
                Patient.user_id == user.id,
                Patient.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if patient is None:
            set_clinic_context(db, None)
            raise _clinic_resolution_not_found(user.id, clinic_id, "patient_profile_unavailable")

    # A2.3-prep: only after every membership/profile check succeeds may the
    # validated user context be bound to this clinic in the trusted ledger.
    # GUC dual-write above is retained for the current RLS policies.
    trusted = db.info.get(TRUSTED_CONTEXT_KEY)
    if trusted is not None:
        nonce = trusted["nonce"]
        db.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"),
            {"c": clinic.id, "n": nonce},
        )
        set_trusted_clinic_context(db, clinic.id, nonce)

    # All authorization/membership/profile checks passed; clinic remains the
    # trusted RLS context for subsequent tenant-scoped queries.
    return ClinicContext(
        user=user,
        clinic=clinic,
        role=membership.role,
        membership=membership,
        doctor=doctor,
        patient=patient,
    )


def accesses_for_user(db: Session, user: User) -> list[ClinicAccess]:
    memberships = (
        db.execute(
            select(ClinicMembership)
            .options(joinedload(ClinicMembership.clinic))
            .where(
                ClinicMembership.user_id == user.id,
                ClinicMembership.status == MembershipStatus.active,
            )
            .order_by(ClinicMembership.created_at)
        )
        .scalars()
        .all()
    )
    accesses: list[ClinicAccess] = []
    for membership in memberships:
        clinic = membership.clinic
        doctor_id = None
        patient_id = None
        if membership.role in {MembershipRole.doctor, MembershipRole.patient}:
            # The membership above is active for this user, so its clinic is a
            # validated tenant context. Profile tables are clinic-scoped by RLS.
            set_clinic_context(db, clinic.id)
        if membership.role == MembershipRole.doctor:
            doctor_id = db.execute(
                select(Doctor.id).where(Doctor.clinic_id == clinic.id, Doctor.user_id == user.id)
            ).scalar_one_or_none()
        if membership.role == MembershipRole.patient:
            patient_id = db.execute(
                select(Patient.id).where(Patient.clinic_id == clinic.id, Patient.user_id == user.id)
            ).scalar_one_or_none()
        accesses.append(
            ClinicAccess(
                clinic_id=clinic.id,
                clinic_name=clinic.name,
                clinic_slug=clinic.slug,
                role=membership.role.value,
                timezone=clinic.timezone,
                currency=clinic.currency,
                doctor_id=doctor_id,
                patient_id=patient_id,
            )
        )
    return accesses


def ensure_patient_membership(
    db: Session, clinic: Clinic, user: User, patient: Patient
) -> ClinicMembership:
    membership = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == clinic.id, ClinicMembership.user_id == user.id
        )
    ).scalar_one_or_none()
    if membership is None:
        membership = ClinicMembership(
            clinic_id=clinic.id,
            user_id=user.id,
            role=MembershipRole.patient,
            status=MembershipStatus.active,
        )
        db.add(membership)
        db.flush()
    return membership
