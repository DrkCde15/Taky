from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_user
from models.models import User as UserModel
from schemas.schemas import AvailabilityInput, AvailabilityResponse
from services import availability_service

router = APIRouter(prefix="/availability", tags=["availability"])


@router.get("", response_model=List[AvailabilityResponse])
def get_availability(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return availability_service.get_rules(db, current_user.id)


@router.put("", response_model=List[AvailabilityResponse])
def save_availability(
    items: List[AvailabilityInput],
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return availability_service.save_rules(db, current_user.id, items)
