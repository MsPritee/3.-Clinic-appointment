import argparse
import sys
from datetime import date, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from app.core.config import settings
from app.core.security import hash_password, utcnow
from app.core.time import combine_local, local_now
from app.db.session import SessionLocal, engine
from app.models.appointment import Appointment, AppointmentStatusHistory, QueueEntry
from app.models.billing import Invoice, InvoiceItem, Payment
from app.models.catalog import Doctor, DoctorService, Patient, Service
from app.models.clinic import (
    Clinic,
    ClinicBranch,
    ClinicMembership,
    ClinicSettings,
)
from app.models.enums import (
    AppointmentSource,
    AppointmentStatus,
    ClinicStatus,
    Gender,
    InvoiceStatus,
    MembershipRole,
    MembershipStatus,
    NotificationType,
    PaymentMethod,
    PaymentStatus,
    QueueStatus,
)
from app.models.identity import PlatformAdmin, User
from app.models.platform import Notification
from app.models.scheduling import DoctorSchedule
from app.services.counters import next_counter, next_reference, queue_counter_name
from app.services.patients import create_patient
from app.services.tenancy import ensure_patient_membership

TABLES = [
    "audit_logs",
    "idempotency_keys",
    "notification_outbox",
    "notifications",
    "refunds",
    "payments",
    "invoice_items",
    "invoices",
    "queue_entries",
    "appointment_status_history",
    "appointments",
    "schedule_exceptions",
    "doctor_schedules",
    "doctor_services",
    "services",
    "doctors",
    "patients",
    "clinic_memberships",
    "clinic_settings",
    "clinic_counters",
    "clinic_branches",
    "clinics",
    "platform_admins",
    "auth_tokens",
    "auth_sessions",
    "users",
]


def reset_database() -> None:
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {', '.join(TABLES)} CASCADE"))


def get_or_create_user(
    db, *, email: str, full_name: str, password: str, phone: str | None = None
) -> User:
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            phone=phone,
            is_verified=True,
        )
        db.add(user)
        db.flush()
    return user


def add_membership(db, clinic: Clinic, user: User, role: MembershipRole) -> ClinicMembership:
    membership = db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == clinic.id, ClinicMembership.user_id == user.id
        )
    ).scalar_one_or_none()
    if membership is None:
        membership = ClinicMembership(
            clinic_id=clinic.id,
            user_id=user.id,
            role=role,
            status=MembershipStatus.active,
        )
        db.add(membership)
        db.flush()
    return membership


def add_branch(db, clinic: Clinic, name: str, address: str, phone: str) -> ClinicBranch:
    branch = ClinicBranch(
        clinic_id=clinic.id,
        name=name,
        address=address,
        phone=phone,
        is_active=True,
    )
    db.add(branch)
    db.flush()
    return branch


def add_service(
    db, clinic: Clinic, name: str, duration: int, price: int, description: str
) -> Service:
    service = Service(
        clinic_id=clinic.id,
        name=name,
        duration_minutes=duration,
        price_minor=price,
        currency=clinic.currency,
        description=description,
        is_active=True,
    )
    db.add(service)
    db.flush()
    return service


def add_doctor(
    db,
    clinic: Clinic,
    branch: ClinicBranch,
    *,
    full_name: str,
    email: str,
    password: str,
    specialty: str,
    qualifications: str,
    services: list[Service],
    weekdays: list[int],
    start_hour: int,
    end_hour: int,
) -> Doctor:
    user = get_or_create_user(db, email=email, full_name=full_name, password=password)
    add_membership(db, clinic, user, MembershipRole.doctor)
    doctor = Doctor(
        clinic_id=clinic.id,
        user_id=user.id,
        display_name=full_name,
        specialty=specialty,
        qualifications=qualifications,
        bio=(
            f"{full_name} is a {specialty.lower()} specialist at {clinic.name}, "
            "focused on clear communication and practical follow-up care."
        ),
        is_active=True,
    )
    db.add(doctor)
    db.flush()
    for service in services:
        db.add(
            DoctorService(
                clinic_id=clinic.id,
                doctor_id=doctor.id,
                service_id=service.id,
            )
        )
    for weekday in weekdays:
        db.add(
            DoctorSchedule(
                clinic_id=clinic.id,
                doctor_id=doctor.id,
                branch_id=branch.id,
                weekday=weekday,
                start_time=time(start_hour, 0),
                end_time=time(end_hour, 0),
                effective_from=local_now(clinic.timezone).date() - timedelta(days=90),
                is_active=True,
            )
        )
    db.flush()
    return doctor


def add_patient(
    db,
    clinic: Clinic,
    *,
    full_name: str,
    phone: str,
    email: str | None,
    gender: Gender,
    dob: date | None = None,
    user: User | None = None,
) -> Patient:
    patient = create_patient(
        db,
        clinic,
        full_name=full_name,
        phone=phone,
        email=email,
        date_of_birth=dob,
        gender=gender,
        address=f"{clinic.name} catchment area",
        user=user,
    )
    return patient


def add_appointment(
    db,
    clinic: Clinic,
    branch: ClinicBranch,
    doctor: Doctor,
    service: Service,
    patient: Patient,
    *,
    start,
    status: AppointmentStatus,
    source: AppointmentSource,
    paid_ratio: float = 0.0,
    method: PaymentMethod = PaymentMethod.cash,
    recorded_by: User | None = None,
    add_queue: bool = False,
) -> Appointment:
    tz = clinic.timezone
    end = start + timedelta(minutes=service.duration_minutes)
    appointment = Appointment(
        clinic_id=clinic.id,
        branch_id=branch.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        service_id=service.id,
        reference=next_reference(db, clinic.id, "appointment_reference", "APT", 6),
        start_at=start,
        end_at=end,
        occupied_start_at=start,
        occupied_end_at=end,
        status=status,
        source=source,
        fee_minor=service.price_minor,
        currency=clinic.currency,
        created_by_user_id=recorded_by.id if recorded_by else None,
    )
    if start < utcnow():
        appointment.created_at = start - timedelta(days=1)
    db.add(appointment)
    db.flush()

    history: list[AppointmentStatus] = [AppointmentStatus.confirmed]
    if status in {
        AppointmentStatus.checked_in,
        AppointmentStatus.in_progress,
        AppointmentStatus.completed,
        AppointmentStatus.no_show,
    }:
        history.append(AppointmentStatus.checked_in)
    if status in {AppointmentStatus.in_progress, AppointmentStatus.completed}:
        history.append(AppointmentStatus.in_progress)
    if status == AppointmentStatus.completed:
        history.append(AppointmentStatus.completed)
    if status == AppointmentStatus.cancelled:
        history.append(AppointmentStatus.cancelled)
    if status == AppointmentStatus.no_show:
        history.append(AppointmentStatus.no_show)
    previous = None
    for index, item in enumerate(dict.fromkeys(history)):
        db.add(
            AppointmentStatusHistory(
                clinic_id=clinic.id,
                appointment_id=appointment.id,
                from_status=previous,
                to_status=item,
                actor_user_id=recorded_by.id if recorded_by else None,
                reason="Seeded demo history",
                created_at=start - timedelta(days=1) + timedelta(minutes=index * 20),
            )
        )
        previous = item

    invoice = Invoice(
        clinic_id=clinic.id,
        appointment_id=appointment.id,
        invoice_number=next_reference(db, clinic.id, "invoice_number", "INV", 6),
        total_minor=service.price_minor,
        currency=clinic.currency,
        status=InvoiceStatus.unpaid,
    )
    invoice.items.append(
        InvoiceItem(
            clinic_id=clinic.id,
            description=service.name,
            quantity=1,
            unit_price_minor=service.price_minor,
            line_total_minor=service.price_minor,
        )
    )
    db.add(invoice)
    db.flush()

    paid_amount = int(service.price_minor * paid_ratio)
    if paid_amount > 0:
        paid_at = start + timedelta(minutes=service.duration_minutes)
        if paid_at > utcnow():
            paid_at = utcnow()
        payment = Payment(
            clinic_id=clinic.id,
            invoice_id=invoice.id,
            amount_minor=paid_amount,
            currency=clinic.currency,
            method=method,
            status=PaymentStatus.succeeded,
            reference="DEMO",
            receipt_number=next_reference(db, clinic.id, "receipt_number", "RCPT", 6),
            recorded_by_user_id=recorded_by.id if recorded_by else None,
            paid_at=paid_at,
        )
        invoice.payments.append(payment)
        if paid_amount >= service.price_minor:
            invoice.status = InvoiceStatus.paid
        else:
            invoice.status = InvoiceStatus.partial
    if status == AppointmentStatus.cancelled:
        invoice.status = InvoiceStatus.void
    db.flush()

    if add_queue:
        queue_date = start.astimezone(ZoneInfo(tz)).date()
        queue_number = next_counter(
            db, clinic.id, queue_counter_name(branch.id, doctor.id, queue_date)
        )
        if status == AppointmentStatus.checked_in:
            queue_status = QueueStatus.waiting
        elif status == AppointmentStatus.in_progress:
            queue_status = QueueStatus.in_progress
        elif status == AppointmentStatus.completed:
            queue_status = QueueStatus.done
        else:
            queue_status = QueueStatus.skipped
        entry = QueueEntry(
            clinic_id=clinic.id,
            branch_id=branch.id,
            doctor_id=doctor.id,
            appointment_id=appointment.id,
            queue_date=queue_date,
            queue_number=queue_number,
            status=queue_status,
            checked_in_at=start - timedelta(minutes=12),
            called_at=start - timedelta(minutes=5) if queue_status != QueueStatus.waiting else None,
            started_at=start
            if queue_status in {QueueStatus.in_progress, QueueStatus.done}
            else None,
            completed_at=start + timedelta(minutes=service.duration_minutes)
            if queue_status == QueueStatus.done
            else None,
        )
        db.add(entry)
        db.flush()
    db.flush()
    return appointment


def seed(db) -> None:
    password = settings.demo_password

    platform_user = get_or_create_user(
        db,
        email="platform@clinicflow.dev",
        full_name="Platform Operator",
        password=password,
    )
    if (
        db.execute(
            select(PlatformAdmin).where(PlatformAdmin.user_id == platform_user.id)
        ).scalar_one_or_none()
        is None
    ):
        db.add(PlatformAdmin(user_id=platform_user.id))

    owner_sunrise = get_or_create_user(
        db,
        email="owner@sunrise.demo",
        full_name="Kavita Rao",
        password=password,
        phone="+919800000001",
    )
    reception_sunrise = get_or_create_user(
        db,
        email="reception@sunrise.demo",
        full_name="Neha Verma",
        password=password,
        phone="+919800000002",
    )
    owner_lakeside = get_or_create_user(
        db,
        email="owner@lakeside.demo",
        full_name="Hassan Al Marri",
        password=password,
        phone="+971500000001",
    )
    reception_lakeside = get_or_create_user(
        db,
        email="reception@lakeside.demo",
        full_name="Mariam Al Suwaidi",
        password=password,
        phone="+971500000002",
    )
    patient_user = get_or_create_user(
        db,
        email="patient@sunrise.demo",
        full_name="Ananya Sharma",
        password=password,
        phone="+919800000010",
    )

    sunrise = Clinic(
        name="Sunrise Family Clinic",
        slug="sunrise",
        timezone="Asia/Kolkata",
        currency="INR",
        status=ClinicStatus.active,
        phone="+91 80 4123 9000",
        email="hello@sunrise.demo",
        address="12 Indiranagar 100ft Road, Bengaluru 560038",
        about=(
            "A neighbourhood family clinic offering general medicine, diabetes care, "
            "vaccinations and preventive health checks with same-day appointments."
        ),
        brand_color="#0E7490",
    )
    lakeside = Clinic(
        name="Lakeside Multispecialty",
        slug="lakeside",
        timezone="Asia/Dubai",
        currency="AED",
        status=ClinicStatus.active,
        phone="+971 4 555 1200",
        email="care@lakeside.demo",
        address="Marina Plaza, Al Marsa Street, Dubai",
        about=(
            "Multispecialty outpatient care in Dubai Marina with dermatology, "
            "physiotherapy, pediatrics and executive health screening."
        ),
        brand_color="#7C3AED",
    )
    db.add_all([sunrise, lakeside])
    db.flush()
    db.add_all(
        [
            ClinicSettings(clinic_id=sunrise.id, opening_hours="Mon-Sat, 9:00 AM - 5:00 PM"),
            ClinicSettings(clinic_id=lakeside.id, opening_hours="Mon-Fri, 9:00 AM - 6:00 PM"),
        ]
    )
    add_membership(db, sunrise, owner_sunrise, MembershipRole.clinic_admin)
    add_membership(db, sunrise, reception_sunrise, MembershipRole.receptionist)
    add_membership(db, lakeside, owner_lakeside, MembershipRole.clinic_admin)
    add_membership(db, lakeside, reception_lakeside, MembershipRole.receptionist)

    sunrise_branch = add_branch(
        db, sunrise, "Indiranagar", "12 Indiranagar 100ft Road, Bengaluru", "+91 80 4123 9000"
    )
    sunrise_branch_two = add_branch(
        db, sunrise, "Whitefield", "88 Whitefield Main Road, Bengaluru", "+91 80 4123 9010"
    )
    lakeside_branch = add_branch(
        db, lakeside, "Dubai Marina", "Marina Plaza, Al Marsa Street, Dubai", "+971 4 555 1200"
    )

    sunrise_services = [
        add_service(
            db,
            sunrise,
            "General Consultation",
            30,
            50000,
            "New or recurring general medicine visit.",
        ),
        add_service(
            db, sunrise, "Follow-up Visit", 15, 30000, "Short review after a recent consultation."
        ),
        add_service(
            db, sunrise, "Diabetes Review", 30, 65000, "HbA1c review, medicines and lifestyle plan."
        ),
        add_service(
            db,
            sunrise,
            "Child Vaccination",
            20,
            85000,
            "Routine paediatric vaccination with records.",
        ),
        add_service(
            db,
            sunrise,
            "Preventive Health Check",
            45,
            150000,
            "Vitals, screening and doctor review.",
        ),
    ]
    lakeside_services = [
        add_service(db, lakeside, "General Consultation", 30, 15000, "Primary care consultation."),
        add_service(
            db, lakeside, "Dermatology Consultation", 30, 25000, "Skin, hair and nail assessment."
        ),
        add_service(
            db, lakeside, "Physiotherapy Session", 45, 27500, "Assessment and guided therapy."
        ),
        add_service(
            db,
            lakeside,
            "Paediatric Consultation",
            30,
            18000,
            "Child health and development review.",
        ),
        add_service(
            db, lakeside, "Executive Health Check", 60, 60000, "Comprehensive screening package."
        ),
    ]

    dr_rao = add_doctor(
        db,
        sunrise,
        sunrise_branch,
        full_name="Dr. Meera Rao",
        email="dr.rao@sunrise.demo",
        password=password,
        specialty="Family Medicine",
        qualifications="MBBS, MD (Family Medicine)",
        services=sunrise_services[:3],
        weekdays=list(range(6)),
        start_hour=9,
        end_hour=17,
    )
    dr_iyer = add_doctor(
        db,
        sunrise,
        sunrise_branch,
        full_name="Dr. Arvind Iyer",
        email="dr.iyer@sunrise.demo",
        password=password,
        specialty="Paediatrics",
        qualifications="MBBS, DCH",
        services=[
            sunrise_services[0],
            sunrise_services[1],
            sunrise_services[3],
            sunrise_services[4],
        ],
        weekdays=list(range(6)),
        start_hour=9,
        end_hour=17,
    )
    dr_hassan = add_doctor(
        db,
        lakeside,
        lakeside_branch,
        full_name="Dr. Layla Hassan",
        email="dr.hassan@lakeside.demo",
        password=password,
        specialty="Dermatology",
        qualifications="MBBS, MD (Dermatology)",
        services=[lakeside_services[0], lakeside_services[1], lakeside_services[4]],
        weekdays=list(range(5)),
        start_hour=9,
        end_hour=18,
    )
    dr_aziz = add_doctor(
        db,
        lakeside,
        lakeside_branch,
        full_name="Dr. Omar Aziz",
        email="dr.aziz@lakeside.demo",
        password=password,
        specialty="Physiotherapy",
        qualifications="BPT, MPT (Orthopaedics)",
        services=[lakeside_services[0], lakeside_services[2], lakeside_services[3]],
        weekdays=list(range(5)),
        start_hour=9,
        end_hour=18,
    )

    ananya = add_patient(
        db,
        sunrise,
        full_name="Ananya Sharma",
        phone="+919800000010",
        email="patient@sunrise.demo",
        gender=Gender.female,
        dob=date(1992, 4, 18),
        user=patient_user,
    )
    ensure_patient_membership(db, sunrise, patient_user, ananya)
    sunrise_patients = [
        ananya,
        add_patient(
            db,
            sunrise,
            full_name="Rohan Mehta",
            phone="+919800000011",
            email="rohan@example.com",
            gender=Gender.male,
            dob=date(1988, 9, 2),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Priya Nair",
            phone="+919800000012",
            email="priya@example.com",
            gender=Gender.female,
            dob=date(1995, 1, 25),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Vikram Singh",
            phone="+919800000013",
            email=None,
            gender=Gender.male,
            dob=date(1979, 11, 9),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Meera Krishnan",
            phone="+919800000014",
            email="meera.k@example.com",
            gender=Gender.female,
            dob=date(1968, 6, 14),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Arjun Das",
            phone="+919800000015",
            email=None,
            gender=Gender.male,
            dob=date(2001, 3, 30),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Fatima Khan",
            phone="+919800000016",
            email="fatima@example.com",
            gender=Gender.female,
            dob=date(1990, 12, 8),
        ),
        add_patient(
            db,
            sunrise,
            full_name="Sanjay Gupta",
            phone="+919800000017",
            email=None,
            gender=Gender.male,
            dob=date(1972, 7, 21),
        ),
    ]
    lakeside_patients = [
        add_patient(
            db,
            lakeside,
            full_name="Noor Al Mansoori",
            phone="+971500000010",
            email="noor@example.com",
            gender=Gender.female,
            dob=date(1986, 2, 17),
        ),
        add_patient(
            db,
            lakeside,
            full_name="Omar Haddad",
            phone="+971500000011",
            email="omar@example.com",
            gender=Gender.male,
            dob=date(1975, 8, 3),
        ),
        add_patient(
            db,
            lakeside,
            full_name="Layla Rahman",
            phone="+971500000012",
            email=None,
            gender=Gender.female,
            dob=date(1998, 10, 29),
        ),
        add_patient(
            db,
            lakeside,
            full_name="Yusuf Khalid",
            phone="+971500000013",
            email="yusuf@example.com",
            gender=Gender.male,
            dob=date(2015, 5, 12),
        ),
        add_patient(
            db,
            lakeside,
            full_name="Sara Thomas",
            phone="+971500000014",
            email="sara@example.com",
            gender=Gender.female,
            dob=date(1991, 3, 6),
        ),
        add_patient(
            db,
            lakeside,
            full_name="Daniel Varghese",
            phone="+971500000015",
            email=None,
            gender=Gender.male,
            dob=date(1983, 12, 19),
        ),
    ]

    methods = [PaymentMethod.cash, PaymentMethod.upi, PaymentMethod.card]
    statuses = [
        AppointmentStatus.completed,
        AppointmentStatus.completed,
        AppointmentStatus.completed,
        AppointmentStatus.no_show,
        AppointmentStatus.cancelled,
        AppointmentStatus.completed,
    ]
    for day_offset in range(-35, 0):
        day = local_now(sunrise.timezone).date() + timedelta(days=day_offset)
        if day.weekday() == 6:
            continue
        for index, hour in enumerate((9, 10, 11, 15)):
            doctor = (dr_rao, dr_iyer)[index % 2]
            service = sunrise_services[(index + day_offset) % 3]
            patient = sunrise_patients[(index + abs(day_offset)) % len(sunrise_patients)]
            status = statuses[(index + abs(day_offset)) % len(statuses)]
            ratio = 1.0 if status == AppointmentStatus.completed and index % 3 != 1 else 0.0
            add_appointment(
                db,
                sunrise,
                sunrise_branch if index % 3 else sunrise_branch_two,
                doctor,
                service,
                patient,
                start=combine_local(day, time(hour, 0), sunrise.timezone),
                status=status,
                source=AppointmentSource.online if index % 2 else AppointmentSource.reception,
                paid_ratio=ratio,
                method=methods[index % len(methods)],
                recorded_by=reception_sunrise,
            )

    today = local_now(sunrise.timezone).date()
    today_plan = [
        (9, 0, dr_rao, sunrise_services[0], sunrise_patients[1], AppointmentStatus.completed, 1.0),
        (
            9,
            30,
            dr_iyer,
            sunrise_services[3],
            sunrise_patients[2],
            AppointmentStatus.completed,
            1.0,
        ),
        (10, 0, dr_rao, sunrise_services[1], ananya, AppointmentStatus.checked_in, 0.0),
        (
            10,
            30,
            dr_iyer,
            sunrise_services[0],
            sunrise_patients[4],
            AppointmentStatus.confirmed,
            0.0,
        ),
        (
            11,
            0,
            dr_rao,
            sunrise_services[2],
            sunrise_patients[3],
            AppointmentStatus.in_progress,
            0.5,
        ),
        (11, 30, dr_iyer, sunrise_services[1], sunrise_patients[5], AppointmentStatus.no_show, 0.0),
        (12, 0, dr_rao, sunrise_services[0], sunrise_patients[6], AppointmentStatus.cancelled, 0.0),
    ]
    for index, (hour, minute, doctor, service, patient, status, ratio) in enumerate(today_plan):
        add_appointment(
            db,
            sunrise,
            sunrise_branch,
            doctor,
            service,
            patient,
            start=combine_local(today, time(hour, minute), sunrise.timezone),
            status=status,
            source=AppointmentSource.reception if index % 2 else AppointmentSource.online,
            paid_ratio=ratio,
            method=methods[index % len(methods)],
            recorded_by=reception_sunrise,
            add_queue=status
            in {
                AppointmentStatus.checked_in,
                AppointmentStatus.in_progress,
                AppointmentStatus.completed,
            },
        )

    for day_offset in range(1, 8):
        day = today + timedelta(days=day_offset)
        if day.weekday() == 6:
            continue
        for index, hour in enumerate((9, 10, 11, 15)):
            doctor = (dr_rao, dr_iyer)[index % 2]
            service = sunrise_services[(index + day_offset) % 3]
            patient = sunrise_patients[(index + day_offset) % len(sunrise_patients)]
            add_appointment(
                db,
                sunrise,
                sunrise_branch,
                doctor,
                service,
                patient,
                start=combine_local(day, time(hour, 0), sunrise.timezone),
                status=AppointmentStatus.confirmed,
                source=AppointmentSource.online if index % 2 else AppointmentSource.reception,
                recorded_by=reception_sunrise,
            )

    lakeside_today = local_now(lakeside.timezone).date()
    for day_offset in range(-20, 0):
        day = lakeside_today + timedelta(days=day_offset)
        if day.weekday() >= 5:
            continue
        for index, hour in enumerate((10, 11, 16)):
            doctor = (dr_hassan, dr_aziz)[index % 2]
            service = lakeside_services[(index + abs(day_offset)) % 3]
            patient = lakeside_patients[(index + abs(day_offset)) % len(lakeside_patients)]
            status = AppointmentStatus.completed if index != 2 else AppointmentStatus.no_show
            add_appointment(
                db,
                lakeside,
                lakeside_branch,
                doctor,
                service,
                patient,
                start=combine_local(day, time(hour, 0), lakeside.timezone),
                status=status,
                source=AppointmentSource.online,
                paid_ratio=1.0 if status == AppointmentStatus.completed else 0.0,
                method=methods[(index + abs(day_offset)) % len(methods)],
                recorded_by=reception_lakeside,
            )
    for day_offset in range(0, 6):
        day = lakeside_today + timedelta(days=day_offset)
        if day.weekday() >= 5:
            continue
        for index, hour in enumerate((9, 11, 14, 17)):
            doctor = (dr_hassan, dr_aziz)[index % 2]
            service = lakeside_services[(index + day_offset) % 3]
            patient = lakeside_patients[(index + day_offset) % len(lakeside_patients)]
            status = (
                AppointmentStatus.checked_in
                if day_offset == 0 and index == 1
                else AppointmentStatus.confirmed
            )
            add_appointment(
                db,
                lakeside,
                lakeside_branch,
                doctor,
                service,
                patient,
                start=combine_local(day, time(hour, 0), lakeside.timezone),
                status=status,
                source=AppointmentSource.online if index % 2 else AppointmentSource.reception,
                paid_ratio=0.0,
                recorded_by=reception_lakeside,
                add_queue=status == AppointmentStatus.checked_in,
            )

    for membership in db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == sunrise.id,
            ClinicMembership.role.in_([MembershipRole.clinic_admin, MembershipRole.receptionist]),
        )
    ).scalars():
        db.add(
            Notification(
                user_id=membership.user_id,
                clinic_id=sunrise.id,
                type=NotificationType.system,
                title="Welcome to ClinicFlow",
                body="Your demo workspace is ready with schedules, patients and live queue data.",
                link="/app/dashboard",
            )
        )
    db.add(
        Notification(
            user_id=patient_user.id,
            clinic_id=sunrise.id,
            type=NotificationType.appointment_booked,
            title="Appointment confirmed",
            body="Your upcoming visit at Sunrise Family Clinic is confirmed.",
            link="/app/appointments",
        )
    )

    db.commit()


def run_seed(reset: bool) -> None:
    with SessionLocal() as db:
        if reset:
            reset_database()
        existing = db.execute(select(Clinic.id)).first()
        if existing and not reset:
            print("Database already contains clinics. Use --reset to reseed the demo data.")
            raise SystemExit(1)
        seed(db)
        clinics = db.execute(select(Clinic)).scalars().all()
        appointments = db.execute(select(Appointment)).scalars().all()
        print("Demo data ready.")
        for clinic in clinics:
            print(f"  {clinic.name}  /public/{clinic.slug}")
        patient_count = len(db.execute(select(Patient.id)).all())
        print(f"  {len(appointments)} appointments, {patient_count} patients")
        print(f"  Sign in: owner@sunrise.demo / {settings.demo_password}")
        print(f"  Platform: platform@clinicflow.dev / {settings.demo_password}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClinicFlow maintenance commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    seed_parser = subparsers.add_parser("seed", help="Load demo clinics and appointments")
    seed_parser.add_argument("--reset", action="store_true", help="Delete existing data first")
    args = parser.parse_args(argv)
    if args.command == "seed":
        run_seed(args.reset)


if __name__ == "__main__":
    main(sys.argv[1:])
