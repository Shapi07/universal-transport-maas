"""Persist naive UTC; display Aktobe civil time (UTC+5)."""
from datetime import timedelta, timezone

AKTOBE_TZ = timezone(timedelta(hours=5), name="Asia/Aqtobe")


def local_time(value, pattern="%Y-%m-%d %H:%M"):
    return value.replace(tzinfo=timezone.utc).astimezone(AKTOBE_TZ).strftime(pattern)


def departure_at(segment):
    return segment.departure_time + timedelta(minutes=segment.delay_minutes or 0)


def arrival_at(segment):
    return segment.arrival_time + timedelta(minutes=segment.delay_minutes or 0)
