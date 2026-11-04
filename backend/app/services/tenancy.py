import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ForbiddenError, NotFoundError
from app.db.session import set_clinic_context
from app.models.catalog import Doctor, Patient
from app.models.clinic import Clinic, ClinicMembership, ClinicSettings
from app.models.enums import ClinicStatus, MembershipRole, MembershipStatus
from app.models.identity import User
from app.schemas.auth import ClinicAccess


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
        raise ForbiddenError("You are not a member of this clinic.")
    clinic = membership.clinic
    if clinic.status != ClinicStatus.active and not allow_suspended:
        raise ForbiddenError("This clinic is currently suspended.")

    # Membership and clinic status are validated above. Only now is the
    # URL-provided clinic id accepted as RLS context, so the profile queries
    # below (and every later tenant query) are scoped to this clinic.
    set_clinic_context(db, clinic.id)

    doctor = None
    patient = None
    if membership.role == MembershipRole.doctor:
        doctor = db.execute(
            select(Doctor).where(
                Doctor.clinic_id == clinic.id, Doctor.user_id == user.id, Doctor.is_active.is_(True)
            )
        ).scalar_one_or_none()
        if doctor is None:
            raise ForbiddenError("Your doctor profile is not active in this clinic.")
    if membership.role == MembershipRole.patient:
        patient = db.execute(
            select(Patient).where(
                Patient.clinic_id == clinic.id,
                Patient.user_id == user.id,
                Patient.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if patient is None:
            raise ForbiddenError("Your patient profile is not active in this clinic.")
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
