import re
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from models.models import Availability, Meeting, MeetingParticipant
from schemas.schemas import AvailableSlot, AvailabilityInput

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DEFAULT_RULES = [
    AvailabilityInput(weekday=d, start_time="09:00", end_time="18:00", slot_minutes=30)
    for d in range(5)  # segunda a sexta
]


def get_rules(db: Session, user_id: int) -> list[Availability]:
    rules = (
        db.query(Availability)
        .filter(Availability.user_id == user_id)
        .order_by(Availability.weekday)
        .all()
    )
    return rules


def save_rules(db: Session, user_id: int, items: list[AvailabilityInput]) -> list[Availability]:
    seen: set[int] = set()
    for item in items:
        if item.weekday not in range(7):
            raise HTTPException(status_code=400, detail="Dia da semana inválido")
        if item.weekday in seen:
            raise HTTPException(status_code=400, detail="Dia da semana duplicado")
        seen.add(item.weekday)
        if not _TIME_RE.match(item.start_time) or not _TIME_RE.match(item.end_time):
            raise HTTPException(status_code=400, detail="Horário deve estar no formato HH:MM")
        if item.start_time >= item.end_time:
            raise HTTPException(status_code=400, detail="O início deve ser antes do fim")
        if not 5 <= item.slot_minutes <= 480:
            raise HTTPException(status_code=400, detail="Intervalo inválido")

    db.query(Availability).filter(Availability.user_id == user_id).delete()
    for item in items:
        db.add(
            Availability(
                user_id=user_id,
                weekday=item.weekday,
                start_time=item.start_time,
                end_time=item.end_time,
                slot_minutes=item.slot_minutes,
            )
        )
    db.commit()
    return get_rules(db, user_id)


def effective_rules(db: Session, user_id: int) -> list[AvailabilityInput]:
    rules = get_rules(db, user_id)
    if rules:
        return [
            AvailabilityInput(
                weekday=r.weekday,
                start_time=r.start_time,
                end_time=r.end_time,
                slot_minutes=r.slot_minutes,
            )
            for r in rules
        ]
    return DEFAULT_RULES


def busy_intervals(db: Session, user_id: int, email: str, day: date) -> list[tuple[datetime, datetime]]:
    participant_ids = [
        row.meeting_id
        for row in db.query(MeetingParticipant).filter(
            or_(
                MeetingParticipant.user_id == user_id,
                MeetingParticipant.email == email,
            )
        )
    ]
    meetings = (
        db.query(Meeting)
        .filter(
            or_(
                Meeting.creator_id == user_id,
                Meeting.id.in_(participant_ids),
            )
        )
        .all()
    )
    return [
        (m.starts_at, m.starts_at + timedelta(minutes=m.duration_minutes))
        for m in meetings
        if m.starts_at.date() == day
    ]


def has_conflict(
    db: Session, user_id: int, email: str, starts_at: datetime, duration_minutes: int
) -> bool:
    end = starts_at + timedelta(minutes=duration_minutes)
    for busy_start, busy_end in busy_intervals(db, user_id, email, starts_at.date()):
        if starts_at < busy_end and end > busy_start:
            return True
    return False


def available_slots(
    db: Session, user_id: int, email: str, day: date, duration_minutes: int
) -> list[AvailableSlot]:
    rule = next(
        (r for r in effective_rules(db, user_id) if r.weekday == day.weekday()), None
    )
    if not rule:
        return []

    start = datetime.combine(day, time.fromisoformat(rule.start_time))
    end = datetime.combine(day, time.fromisoformat(rule.end_time))
    now = datetime.now() + timedelta(minutes=15)
    busy = busy_intervals(db, user_id, email, day)

    slots: list[AvailableSlot] = []
    cursor = start
    while cursor + timedelta(minutes=duration_minutes) <= end:
        finish = cursor + timedelta(minutes=duration_minutes)
        if cursor > now and not any(cursor < b_end and finish > b_start for b_start, b_end in busy):
            slots.append(AvailableSlot(start=cursor, label=cursor.strftime("%H:%M")))
        cursor += timedelta(minutes=rule.slot_minutes)
    return slots
