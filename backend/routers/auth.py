from typing import Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from core.config import settings
from core.database import get_db
from core.security import get_current_user, get_current_admin
from schemas.schemas import UserCreate, User, Token, RefreshRequest, InviteResponse, UserUpdate, ForgotPasswordRequest, ResetPasswordRequest
from services import auth_service
from models.models import User as UserModel
from services.rate_limit import enforce_rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _invite_frontend_url(request: Request) -> str:
    configured_url = settings.FRONTEND_URL.rstrip("/")
    configured_host = urlsplit(configured_url).hostname
    request_host = request.url.hostname

    if configured_url and not (
        configured_host in _LOCAL_HOSTS and request_host not in _LOCAL_HOSTS
    ):
        return configured_url
    return str(request.base_url).rstrip("/")


def _set_refresh_cookie(response: Response, token: str) -> None:
    """O refresh token fica em HttpOnly: JS nao consegue le-lo."""
    response.set_cookie(
        key="refresh_token",
        value=token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/auth",
    )


@router.post("/register", response_model=User)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    return auth_service.register_user(db, user_data)


@router.post("/token", response_model=Token)
async def login(
    http_request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    enforce_rate_limit(
        db,
        http_request,
        action="login",
        limit=10,
        window_seconds=60,
        identity=form_data.username,
    )
    user = auth_service.authenticate_user(db, form_data.username, form_data.password)
    tokens = auth_service.create_user_tokens(user)
    _set_refresh_cookie(response, tokens["refresh_token"])
    return tokens


@router.post("/refresh", response_model=Token)
def refresh_token(
    http_request: Request,
    response: Response,
    request: Optional[RefreshRequest] = None,
    db: Session = Depends(get_db),
    refresh_cookie: Optional[str] = Cookie(default=None, alias="refresh_token"),
):
    enforce_rate_limit(
        db,
        http_request,
        action="refresh",
        limit=30,
        window_seconds=60,
    )
    # Mantem compatibilidade com clientes que ainda enviam o token no body.
    token = (request.refresh_token if request else None) or refresh_cookie
    if not token:
        raise HTTPException(status_code=401, detail="Sessão expirada. Faça login novamente.")
    tokens = auth_service.refresh_access_token(db, token)
    _set_refresh_cookie(response, tokens["refresh_token"])
    return tokens


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("refresh_token", path="/auth")
    return {"message": "Sessão encerrada"}


@router.get("/me", response_model=User)
def get_me(current_user: UserModel = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=User)
def update_me(
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    return auth_service.update_user(db, current_user.id, user_data)


@router.post("/invite", response_model=InviteResponse)
def create_invite(
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_admin),
):
    invite = auth_service.create_invite_token(db, current_user.id)
    return InviteResponse(
        token=invite.token,
        expires_at=invite.expires_at,
        invite_url=f"{_invite_frontend_url(request)}/register?token={invite.token}",
    )


@router.post("/invite/validate")
def validate_invite(token: str, db: Session = Depends(get_db)):
    auth_service.validate_invite_token(db, token)
    return {"valid": True}


@router.post("/forgot-password")
def forgot_password(
    req: ForgotPasswordRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(
        db,
        http_request,
        action="forgot-password",
        limit=5,
        window_seconds=60 * 60,
        identity=req.email,
    )
    try:
        auth_service.create_password_reset_token(db, req.email)
    except HTTPException as exc:
        if exc.status_code == 404:
            return {"message": "Se o e-mail estiver cadastrado, voce recebera um link de redefinicao"}
        raise
    return {"message": "Se o e-mail estiver cadastrado, voce recebera um link de redefinicao"}


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    auth_service.reset_password(db, req.token, req.password)
    return {"message": "Senha redefinida com sucesso"}
