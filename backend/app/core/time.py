from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo


def clinic_zone(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name)
    except Exception:
        return ZoneInfo("UTC")


def to_local(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(clinic_zone(timezone_name))


def local_date(value: datetime, timezone_name: str) -> date:
    return to_local(value, timezone_name).date()


def local_now(timezone_name: str) -> datetime:
    return datetime.now(UTC).astimezone(clinic_zone(timezone_name))


def combine_local(day: date, clock: time, timezone_name: str) -> datetime:
    """Combine a local clinic date/time into an aware instant.

    Uses fold=0 for ambiguous DST times and normalizes nonexistent times forward.
    """
    zone = clinic_zone(timezone_name)
    naive = datetime.combine(day, clock)
    localized = naive.replace(tzinfo=zone, fold=0)
    normalized = localized.astimezone(UTC).astimezone(zone)
    return normalized


def is_nonexistent_local(day: date, clock: time, timezone_name: str) -> bool:
    zone = clinic_zone(timezone_name)
    naive = datetime.combine(day, clock)
    localized = naive.replace(tzinfo=zone, fold=0)
    roundtrip = localized.astimezone(UTC).astimezone(zone)
    return roundtrip.replace(tzinfo=None) != naive
