from datetime import date
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_user
from models.models import User as UserModel
from schemas.schemas import AvailableSlot, MeetingCreate, MeetingResponse
from services import availability_service, meeting_service

router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.post("", response_model=MeetingResponse, status_code=201)
def create_meeting(
    data: MeetingCreate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return meeting_service.create_meeting(db, data, current_user)


@router.get("", response_model=List[MeetingResponse])
def list_meetings(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return meeting_service.get_meetings(db, current_user, from_date, to_date)


@router.get("/available-slots", response_model=List[AvailableSlot])
def available_slots(
    day: date,
    duration: int = Query(default=30, ge=5, le=480),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return availability_service.available_slots(
        db, current_user.id, current_user.email, day, duration
    )


@router.delete("/{meeting_id}")
def delete_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    meeting_service.delete_meeting(db, meeting_id, current_user)
    return {"message": "Reunião excluída"}
