from sqlalchemy.orm import Session
from models.models import User, InviteToken, PasswordResetToken
from schemas.schemas import UserCreate, UserUpdate
from core.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from core.config import settings
from fastapi import HTTPException, status
from datetime import datetime, timedelta
import secrets
import logging
from utils.email import enviar_email_reset_senha

logger = logging.getLogger(__name__)


def register_user(db: Session, user_data: UserCreate) -> User:
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="E-mail já cadastrado")

    invite = (
        validate_invite_token(db, user_data.invite_token)
        if user_data.invite_token
        else None
    )
    hashed_password = hash_password(user_data.password)
    user_count = db.query(User).count()

    if user_count == 0:
        role = "admin"
    else:
        role = "member"

    avatar = user_data.avatar or f"https://api.dicebear.com/7.x/avataaars/svg?seed={user_data.name}"
    db_user = User(
        name=user_data.name,
        email=user_data.email,
        password=hashed_password,
        role=role,
        avatar=avatar,
    )
    db.add(db_user)
    if invite:
        invite.used = 1
    db.commit()
    db.refresh(db_user)
    return db_user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password):
        raise HTTPException(status_code=400, detail="E-mail ou senha incorretos")
    return user


def create_user_tokens(user: User) -> dict:
    access_token = create_access_token(data={"sub": user.email, "user_id": user.id, "role": user.role})
    refresh_token = create_refresh_token(data={"sub": user.email, "user_id": user.id, "role": user.role})
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
    }


def refresh_access_token(db: Session, refresh_token: str) -> dict:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Token de atualização inválido")

    email = payload.get("sub")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=401, detail="Usuário não encontrado")

    return create_user_tokens(user)


def create_invite_token(db: Session, user_id: int) -> InviteToken:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(days=7)
    invite = InviteToken(
        token=token,
        created_by=user_id,
        expires_at=expires_at,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return invite


def validate_invite_token(db: Session, token: str) -> InviteToken:
    invite = (
        db.query(InviteToken)
        .filter(InviteToken.token == token)
        .with_for_update()
        .first()
    )
    if not invite:
        raise HTTPException(status_code=404, detail="Token de convite inválido")
    if invite.used:
        raise HTTPException(status_code=400, detail="Token de convite já usado")
    if invite.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token de convite expirado")
    return invite


def use_invite_token(db: Session, token: str) -> None:
    invite = validate_invite_token(db, token)
    invite.used = 1
    db.commit()

def create_password_reset_token(db: Session, email: str) -> PasswordResetToken:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado")

    token = secrets.token_urlsafe(48)
    expires_at = datetime.utcnow() + timedelta(hours=1)

    reset = PasswordResetToken(
        user_id=user.id,
        token=token,
        expires_at=expires_at,
    )
    db.add(reset)
    db.commit()
    db.refresh(reset)

    try:
        ok = enviar_email_reset_senha(destinatario=user.email, nome=user.name, token=token)
        if not ok:
            logger.warning("Falha ao enviar e-mail de reset para %s (provedor retornou False)", email)
            db.delete(reset)
            db.commit()
            raise HTTPException(status_code=500, detail="Erro ao enviar e-mail de redefinição. Verifique se o Google Script está configurado corretamente.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Erro inesperado ao enviar e-mail de reset: %s", exc, exc_info=True)
        db.delete(reset)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Erro inesperado ao enviar e-mail: {exc}")

    return reset


def verify_reset_token(db: Session, token: str) -> PasswordResetToken:
    reset = db.query(PasswordResetToken).filter(PasswordResetToken.token == token).first()
    if not reset:
        raise HTTPException(status_code=404, detail="Token de redefinicao invalido")
    if reset.used:
        raise HTTPException(status_code=400, detail="Token de redefinicao ja utilizado")
    if reset.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token de redefinicao expirado")
    return reset


def reset_password(db: Session, token: str, new_password: str) -> User:
    reset = verify_reset_token(db, token)
    user = db.query(User).filter(User.id == reset.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado")

    user.password = hash_password(new_password)
    reset.used = 1
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, update_data: UserUpdate) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    
    if update_data.email and update_data.email != user.email:
        existing = db.query(User).filter(User.email == update_data.email).first()
        if existing:
            raise HTTPException(status_code=400, detail="E-mail já cadastrado")
        user.email = update_data.email
        
    if update_data.name is not None:
        user.name = update_data.name
    if update_data.avatar is not None:
        user.avatar = update_data.avatar
        
    db.commit()
    db.refresh(user)
    return user
