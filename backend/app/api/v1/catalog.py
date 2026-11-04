import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import hash_password
from app.core.time import combine_local
from app.models.catalog import Doctor, DoctorService, Patient, Service
from app.models.clinic import ClinicBranch, ClinicMembership
from app.models.enums import Gender, MembershipRole, MembershipStatus, ScheduleExceptionType
from app.models.identity import User
from app.models.scheduling import DoctorSchedule, ScheduleException
from app.schemas.catalog import (
    DoctorCreate,
    DoctorOut,
    DoctorUpdate,
    PatientCreate,
    PatientListResponse,
    PatientOut,
    PatientUpdate,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)
from app.schemas.scheduling import (
    ExceptionCreate,
    ExceptionOut,
    ScheduleCreate,
    ScheduleOut,
)
from app.services.audit import write_audit
from app.services.auth import normalize_email
from app.services.idempotency import (
    complete_idempotency,
    normalise_idempotency_key,
    patient_key,
    patient_request_hash,
    replay_patient,
    reserve_idempotency,
    user_scope,
)
from app.services.patients import create_patient, find_patient, get_patient, normalize_phone
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Catalog"])

admin_only = require_roles(MembershipRole.clinic_admin)
staff_view = require_roles(
    MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor
)
clinical_staff = require_roles(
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


def _clinical_staff_with_rls():
    """Helper to create clinical staff dependency with RLS context."""
    allowed = {MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor}
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


admin_only_rls = _admin_only_with_rls()
staff_view_rls = _staff_view_with_rls()
clinical_staff_rls = _clinical_staff_with_rls()


def _service_out(db: Session, service: Service) -> ServiceOut:
    doctor_ids = (
        db.execute(
            select(DoctorService.doctor_id).where(
                DoctorService.clinic_id == service.clinic_id,
                DoctorService.service_id == service.id,
            )
        )
        .scalars()
        .all()
    )
    return ServiceOut(
        id=service.id,
        name=service.name,
        description=service.description,
        duration_minutes=service.duration_minutes,
        price_minor=service.price_minor,
        currency=service.currency,
        is_active=service.is_active,
        doctor_ids=list(doctor_ids),
    )


def _doctor_out(db: Session, doctor: Doctor) -> DoctorOut:
    user = db.get(User, doctor.user_id)
    service_ids = (
        db.execute(
            select(DoctorService.service_id).where(
                DoctorService.clinic_id == doctor.clinic_id,
                DoctorService.doctor_id == doctor.id,
            )
        )
        .scalars()
        .all()
    )
    return DoctorOut(
        id=doctor.id,
        display_name=doctor.display_name,
        specialty=doctor.specialty,
        qualifications=doctor.qualifications,
        bio=doctor.bio,
        registration_no=doctor.registration_no,
        is_active=doctor.is_active,
        email=user.email if user else None,
        service_ids=list(service_ids),
    )


def _patient_out(patient: Patient) -> PatientOut:
    return PatientOut(
        id=patient.id,
        patient_number=patient.patient_number,
        full_name=patient.full_name,
        phone=patient.phone,
        email=patient.email,
        date_of_birth=patient.date_of_birth,
        gender=patient.gender.value if patient.gender else None,
        address=patient.address,
        is_active=patient.is_active,
        created_at=patient.created_at,
    )


@router.get("/services", response_model=list[ServiceOut])
def list_services(
    include_inactive: bool = Query(default=False),
    context: ClinicContext = Depends(staff_view_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> list[ServiceOut]:
    query = select(Service).where(Service.clinic_id == context.clinic_id)
    if not include_inactive:
        query = query.where(Service.is_active.is_(True))
    services = db.execute(query.order_by(Service.name)).scalars().all()
    return [_service_out(db, service) for service in services]


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ServiceOut:
    service = Service(
        clinic_id=context.clinic_id,
        name=payload.name.strip(),
        description=payload.description,
        duration_minutes=payload.duration_minutes,
        price_minor=payload.price_minor,
        currency=(payload.currency or context.clinic.currency).upper(),
    )
    db.add(service)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("SERVICE_EXISTS", "A service with this name already exists.") from exc
    db.refresh(service)
    return _service_out(db, service)


@router.patch("/services/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: uuid.UUID,
    payload: ServiceUpdate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ServiceOut:
    service = db.execute(
        select(Service).where(Service.id == service_id, Service.clinic_id == context.clinic_id)
    ).scalar_one_or_none()
    if service is None:
        raise NotFoundError("Service not found.")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        data["name"] = data["name"].strip()
    for field, value in data.items():
        setattr(service, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("SERVICE_EXISTS", "A service with this name already exists.") from exc
    db.refresh(service)
    return _service_out(db, service)


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(
    include_inactive: bool = Query(default=False),
    context: ClinicContext = Depends(staff_view_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> list[DoctorOut]:
    query = select(Doctor).where(Doctor.clinic_id == context.clinic_id)
    if not include_inactive:
        query = query.where(Doctor.is_active.is_(True))
    doctors = db.execute(query.order_by(Doctor.display_name)).scalars().all()
    return [_doctor_out(db, doctor) for doctor in doctors]


@router.post("/doctors", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
def create_doctor(
    payload: DoctorCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorOut:
    email = normalize_email(payload.email)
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
    membership = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == context.clinic_id,
            ClinicMembership.user_id == user.id,
        )
    ).scalar_one_or_none()
    if membership is not None:
        raise ConflictError("MEMBERSHIP_EXISTS", "This person is already part of the clinic.")
    db.add(
        ClinicMembership(
            clinic_id=context.clinic_id,
            user_id=user.id,
            role=MembershipRole.doctor,
            status=MembershipStatus.active,
        )
    )
    doctor = Doctor(
        clinic_id=context.clinic_id,
        user_id=user.id,
        display_name=payload.full_name.strip(),
        specialty=payload.specialty,
        qualifications=payload.qualifications,
        bio=payload.bio,
        registration_no=payload.registration_no,
        is_active=True,
    )
    db.add(doctor)
    db.flush()
    _set_doctor_services(db, context.clinic_id, doctor, payload.service_ids)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="doctor.created",
        resource_type="doctor",
        resource_id=doctor.id,
        meta={"email": email},
    )
    db.commit()
    return _doctor_out(db, doctor)


@router.patch("/doctors/{doctor_id}", response_model=DoctorOut)
def update_doctor(
    doctor_id: uuid.UUID,
    payload: DoctorUpdate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorOut:
    doctor = db.execute(
        select(Doctor).where(Doctor.id == doctor_id, Doctor.clinic_id == context.clinic_id)
    ).scalar_one_or_none()
    if doctor is None:
        raise NotFoundError("Doctor not found.")
    data = payload.model_dump(exclude_unset=True)
    service_ids = data.pop("service_ids", None)
    for field, value in data.items():
        setattr(doctor, field, value)
    if service_ids is not None:
        _set_doctor_services(db, context.clinic_id, doctor, service_ids, replace=True)
    changed = set(data.keys())
    if service_ids is not None:
        changed.add("service_ids")
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="doctor.updated",
        resource_type="doctor",
        resource_id=doctor.id,
        meta={"fields": sorted(changed)},
    )
    db.commit()
    return _doctor_out(db, doctor)


def _set_doctor_services(
    db: Session,
    clinic_id: uuid.UUID,
    doctor: Doctor,
    service_ids: list[uuid.UUID],
    *,
    replace: bool = False,
) -> None:
    valid = set(
        db.execute(
            select(Service.id).where(Service.clinic_id == clinic_id, Service.id.in_(service_ids))
        )
        .scalars()
        .all()
    )
    for service_id in dict.fromkeys(service_ids):
        if service_id not in valid:
            raise ValidationError("One of the selected services was not found.")
    if replace:
        db.execute(
            delete(DoctorService).where(
                DoctorService.clinic_id == clinic_id, DoctorService.doctor_id == doctor.id
            )
        )
    for service_id in dict.fromkeys(service_ids):
        db.add(
            DoctorService(
                clinic_id=clinic_id,
                doctor_id=doctor.id,
                service_id=service_id,
            )
        )


@router.delete("/doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_doctor(
    doctor_id: uuid.UUID,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> None:
    doctor = db.execute(
        select(Doctor).where(Doctor.id == doctor_id, Doctor.clinic_id == context.clinic_id)
    ).scalar_one_or_none()
    if doctor is None:
        raise NotFoundError("Doctor not found.")
    doctor.is_active = False
    membership = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == context.clinic_id,
            ClinicMembership.user_id == doctor.user_id,
        )
    ).scalar_one_or_none()
    if membership is not None:
        membership.status = MembershipStatus.inactive
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="doctor.deactivated",
        resource_type="doctor",
        resource_id=doctor.id,
    )
    db.commit()


@router.get("/patients", response_model=PatientListResponse)
def list_patients(
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: ClinicContext = Depends(clinical_staff_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PatientListResponse:
    query = select(Patient).where(
        Patient.clinic_id == context.clinic_id, Patient.is_active.is_(True)
    )
    count_query = select(func.count(Patient.id)).where(
        Patient.clinic_id == context.clinic_id, Patient.is_active.is_(True)
    )
    if search:
        like = f"%{search.strip()}%"
        condition = or_(
            Patient.full_name.ilike(like),
            Patient.phone.ilike(like),
            Patient.email.ilike(like),
            Patient.patient_number.ilike(like),
        )
        query = query.where(condition)
        count_query = count_query.where(condition)
    total = int(db.execute(count_query).scalar_one())
    rows = (
        db.execute(
            query.order_by(Patient.full_name).offset((page - 1) * page_size).limit(page_size)
        )
        .scalars()
        .all()
    )
    return PatientListResponse(
        items=[_patient_out(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/patients", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient_record(
    payload: PatientCreate,
    request: Request,
    context: ClinicContext = Depends(clinical_staff_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PatientOut:
    caller_key = normalise_idempotency_key(request.headers.get("Idempotency-Key"))
    scope: str | None = None
    stored_key: str | None = None
    request_hash: str | None = None
    if caller_key is not None:
        scope = user_scope(context.user_id)
        stored_key = patient_key(context.clinic_id, caller_key)
        request_hash = patient_request_hash(payload)
        reservation = reserve_idempotency(
            db,
            scope=scope,
            key=stored_key,
            request_hash=request_hash,
        )
        # The cached response is returned before the duplicate check: a replay
        # must succeed even though the patient created by the first attempt now
        # exists and would otherwise raise PATIENT_EXISTS.
        if not reservation.acquired:
            return replay_patient(
                reservation.record,
                clinic_id=context.clinic_id,
                request_hash=request_hash,
            )

    duplicate = find_patient(
        db,
        context.clinic_id,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
    )
    if duplicate is not None:
        # The reservation above (if any) rolls back with this exception, so the
        # key stays usable for a different payload.
        raise ConflictError(
            "PATIENT_EXISTS",
            "A patient with this phone or email already exists.",
            {"patient_id": str(duplicate.id)},
        )
    patient = create_patient(
        db,
        context.clinic,
        full_name=payload.full_name,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        address=payload.address,
    )
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="patient.created",
        resource_type="patient",
        resource_id=patient.id,
        meta={"patient_number": patient.patient_number},
    )
    result = _patient_out(patient)
    if scope is not None and stored_key is not None:
        complete_idempotency(
            db,
            scope=scope,
            key=stored_key,
            status_code=status.HTTP_201_CREATED,
            response_json={
                "clinic_id": str(context.clinic_id),
                "patient": result.model_dump(mode="json"),
            },
        )
    db.commit()
    return result


@router.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient_record(
    patient_id: uuid.UUID,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PatientOut:
    if context.role == MembershipRole.patient:
        if context.patient is None or context.patient.id != patient_id:
            raise NotFoundError("Patient not found.")
    patient = get_patient(db, context.clinic_id, patient_id)
    return _patient_out(patient)


@router.patch("/patients/{patient_id}", response_model=PatientOut)
def update_patient_record(
    patient_id: uuid.UUID,
    payload: PatientUpdate,
    context: ClinicContext = Depends(clinical_staff_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PatientOut:
    patient = get_patient(db, context.clinic_id, patient_id)
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data:
        data["phone"] = normalize_phone(data["phone"])
    if "email" in data and data["email"]:
        data["email"] = normalize_email(data["email"])
    if "gender" in data and data["gender"]:
        patient.gender = Gender(data["gender"])
        data.pop("gender")
    for field, value in data.items():
        setattr(patient, field, value)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="patient.updated",
        resource_type="patient",
        resource_id=patient.id,
        meta={"fields": sorted(data.keys())},
    )
    db.commit()
    return _patient_out(patient)


@router.get("/schedules", response_model=list[ScheduleOut])
def list_schedules(
    doctor_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(staff_view_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> list[ScheduleOut]:
    query = select(DoctorSchedule).where(DoctorSchedule.clinic_id == context.clinic_id)
    if context.role == MembershipRole.doctor:
        if context.doctor is None:
            raise ForbiddenError("Doctor profile not found.")
        query = query.where(DoctorSchedule.doctor_id == context.doctor.id)
    elif doctor_id:
        query = query.where(DoctorSchedule.doctor_id == doctor_id)
    rows = (
        db.execute(query.order_by(DoctorSchedule.weekday, DoctorSchedule.start_time))
        .scalars()
        .all()
    )
    return [ScheduleOut.model_validate(row) for row in rows]


@router.post("/schedules", response_model=ScheduleOut, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ScheduleOut:
    _ensure_doctor_and_branch(db, context.clinic_id, payload.doctor_id, payload.branch_id)
    schedule = DoctorSchedule(
        clinic_id=context.clinic_id,
        doctor_id=payload.doctor_id,
        branch_id=payload.branch_id,
        weekday=payload.weekday,
        start_time=payload.start_time,
        end_time=payload.end_time,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        is_active=payload.is_active,
    )
    db.add(schedule)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="schedule.created",
        resource_type="doctor_schedule",
        resource_id=schedule.id,
        meta={"doctor_id": str(payload.doctor_id), "weekday": payload.weekday},
    )
    db.commit()
    db.refresh(schedule)
    return ScheduleOut.model_validate(schedule)


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    schedule_id: uuid.UUID,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> None:
    schedule = db.execute(
        select(DoctorSchedule).where(
            DoctorSchedule.id == schedule_id,
            DoctorSchedule.clinic_id == context.clinic_id,
        )
    ).scalar_one_or_none()
    if schedule is None:
        raise NotFoundError("Schedule not found.")
    db.delete(schedule)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="schedule.deleted",
        resource_type="doctor_schedule",
        resource_id=schedule_id,
    )
    db.commit()


@router.get("/schedule-exceptions", response_model=list[ExceptionOut])
def list_exceptions(
    from_at: datetime | None = Query(default=None),
    to_at: datetime | None = Query(default=None),
    doctor_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(staff_view_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> list[ExceptionOut]:
    query = select(ScheduleException).where(ScheduleException.clinic_id == context.clinic_id)
    if context.role == MembershipRole.doctor:
        if context.doctor is None:
            raise ForbiddenError("Doctor profile not found.")
        query = query.where(ScheduleException.doctor_id == context.doctor.id)
    elif doctor_id:
        query = query.where(ScheduleException.doctor_id == doctor_id)
    if from_at:
        query = query.where(ScheduleException.ends_at > from_at)
    if to_at:
        query = query.where(ScheduleException.starts_at < to_at)
    rows = db.execute(query.order_by(ScheduleException.starts_at)).scalars().all()
    return [ExceptionOut.model_validate(row) for row in rows]


@router.post(
    "/schedule-exceptions", response_model=ExceptionOut, status_code=status.HTTP_201_CREATED
)
def create_exception(
    payload: ExceptionCreate,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ExceptionOut:
    _ensure_doctor_and_branch(db, context.clinic_id, payload.doctor_id, payload.branch_id)
    starts_at = payload.starts_at
    ends_at = payload.ends_at
    if starts_at.tzinfo is None:
        starts_at = combine_local(starts_at.date(), starts_at.time(), context.timezone)
    if ends_at.tzinfo is None:
        ends_at = combine_local(ends_at.date(), ends_at.time(), context.timezone)
    if ends_at <= starts_at:
        raise ValidationError("End must be after start.")
    exception = ScheduleException(
        clinic_id=context.clinic_id,
        doctor_id=payload.doctor_id,
        branch_id=payload.branch_id,
        starts_at=starts_at,
        ends_at=ends_at,
        exception_type=ScheduleExceptionType(payload.exception_type),
        reason=payload.reason,
    )
    db.add(exception)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="schedule_exception.created",
        resource_type="schedule_exception",
        resource_id=exception.id,
        meta={"type": payload.exception_type},
    )
    db.commit()
    db.refresh(exception)
    return ExceptionOut.model_validate(exception)


@router.delete("/schedule-exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exception(
    exception_id: uuid.UUID,
    context: ClinicContext = Depends(admin_only_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> None:
    exception = db.execute(
        select(ScheduleException).where(
            ScheduleException.id == exception_id,
            ScheduleException.clinic_id == context.clinic_id,
        )
    ).scalar_one_or_none()
    if exception is None:
        raise NotFoundError("Schedule exception not found.")
    db.delete(exception)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="schedule_exception.deleted",
        resource_type="schedule_exception",
        resource_id=exception_id,
    )
    db.commit()


def _ensure_doctor_and_branch(
    db: Session, clinic_id: uuid.UUID, doctor_id: uuid.UUID, branch_id: uuid.UUID
) -> None:
    doctor = db.execute(
        select(Doctor.id).where(Doctor.id == doctor_id, Doctor.clinic_id == clinic_id)
    ).scalar_one_or_none()
    if doctor is None:
        raise NotFoundError("Doctor not found.")
    branch = db.execute(
        select(ClinicBranch.id).where(
            ClinicBranch.id == branch_id, ClinicBranch.clinic_id == clinic_id
        )
    ).scalar_one_or_none()
    if branch is None:
        raise NotFoundError("Branch not found.")
