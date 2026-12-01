import secrets
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from models.models import Meeting, MeetingParticipant, Team, TeamMember, User
from schemas.schemas import MeetingCreate
from services.authz import get_membership, is_system_admin
from services import availability_service
from utils.email import enviar_email


def serialize_meeting(meeting: Meeting) -> dict:
    return {
        "id": meeting.id,
        "title": meeting.title,
        "starts_at": meeting.starts_at,
        "duration_minutes": meeting.duration_minutes,
        "description": meeting.description,
        "creator_id": meeting.creator_id,
        "team_id": meeting.team_id,
        "participants": [
            {
                "id": p.user.id if p.user else None,
                "name": p.user.name if p.user else (p.name or p.email or "Convidado"),
                "email": p.user.email if p.user else (p.email or ""),
            }
            for p in meeting.participants
        ],
    }


def _accessible_team_ids(db: Session, user: User) -> list[int]:
    if is_system_admin(user):
        return [t.id for t in db.query(Team).all()]
    return [
        tm.team_id
        for tm in db.query(TeamMember).filter(TeamMember.user_id == user.id).all()
    ]


def create_meeting(db: Session, data: MeetingCreate, current_user: User) -> dict:
    team = None
    if data.team_id is not None:
        team = db.query(Team).filter(Team.id == data.team_id).first()
        if not team:
            raise HTTPException(status_code=404, detail="Equipe não encontrada")
        if not is_system_admin(current_user) and not get_membership(db, current_user, team.id):
            raise HTTPException(status_code=403, detail="Você não pertence a esta equipe")
    else:
        team = (
            db.query(Team)
            .join(TeamMember)
            .filter(TeamMember.user_id == current_user.id)
            .first()
        )

    team_member_ids: set[int] = set()
    if team:
        team_member_ids = {
            row.user_id
            for row in db.query(TeamMember).filter(TeamMember.team_id == team.id).all()
        }

    # Resolve participantes: usuarios do sistema e convidados externos.
    entries: dict[str, dict] = {}

    def add_user(user: User) -> None:
        if team and not is_system_admin(current_user) and user.id not in team_member_ids:
            raise HTTPException(
                status_code=400,
                detail=f"{user.name} não é membro da equipe",
            )
        entries[f"user:{user.id}"] = {
            "user_id": user.id,
            "name": user.name,
            "email": user.email,
        }

    add_user(current_user)
    for user_id in set(data.participant_ids):
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=400, detail=f"Usuário {user_id} não encontrado")
        add_user(user)

    for item in data.participants:
        if item.id is not None:
            user = db.query(User).filter(User.id == item.id).first()
            if not user:
                raise HTTPException(status_code=400, detail=f"Usuário {item.id} não encontrado")
            add_user(user)
            continue

        raw_name = (item.name or "").strip()
        raw_email = (item.email or "").strip().lower()
        if not raw_name and not raw_email:
            continue
        # Se o e-mail digitado pertence a um usuario, usa a conta dele.
        if raw_email:
            existing = db.query(User).filter(User.email == raw_email).first()
            if existing:
                add_user(existing)
                continue
        name = raw_name or raw_email
        key = f"guest:{raw_email or name.lower()}"
        entries[key] = {
            "user_id": None,
            "name": name[:100],
            "email": raw_email[:255],
        }

    if availability_service.has_conflict(
        db, current_user.id, current_user.email, data.starts_at, data.duration_minutes
    ):
        raise HTTPException(status_code=409, detail="Você já tem uma reunião nesse horário")

    meeting = Meeting(
        title=data.title,
        starts_at=data.starts_at,
        duration_minutes=data.duration_minutes,
        description=data.description,
        creator_id=current_user.id,
        team_id=team.id if team else None,
    )
    db.add(meeting)
    db.flush()
    for entry in entries.values():
        db.add(
            MeetingParticipant(
                meeting_id=meeting.id,
                user_id=entry["user_id"],
                name=entry["name"],
                email=entry["email"],
            )
        )
    db.commit()

    created = (
        db.query(Meeting)
        .options(
            selectinload(Meeting.participants).selectinload(MeetingParticipant.user)
        )
        .filter(Meeting.id == meeting.id)
        .one()
    )
    return serialize_meeting(created)


def get_meetings(
    db: Session,
    current_user: User,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[dict]:
    query = (
        db.query(Meeting)
        .options(
            selectinload(Meeting.participants).selectinload(MeetingParticipant.user)
        )
    )
    if not is_system_admin(current_user):
        team_ids = _accessible_team_ids(db, current_user)
        participant_ids = [
            row.meeting_id
            for row in db.query(MeetingParticipant).filter(
                or_(
                    MeetingParticipant.user_id == current_user.id,
                    MeetingParticipant.email == current_user.email,
                )
            )
        ]
        query = query.filter(
            or_(
                Meeting.team_id.in_(team_ids),
                Meeting.creator_id == current_user.id,
                Meeting.id.in_(participant_ids),
            )
        )
    if from_date:
        query = query.filter(Meeting.starts_at >= datetime.combine(from_date, time.min))
    if to_date:
        query = query.filter(
            Meeting.starts_at < datetime.combine(to_date + timedelta(days=1), time.min)
        )
    return [serialize_meeting(m) for m in query.order_by(Meeting.starts_at).all()]


def delete_meeting(db: Session, meeting_id: int, current_user: User) -> None:
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Reunião não encontrada")
    # Apenas quem criou (ou o admin do sistema) pode excluir.
    if not is_system_admin(current_user) and meeting.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Sem permissão para excluir esta reunião")
    db.delete(meeting)
    db.commit()
