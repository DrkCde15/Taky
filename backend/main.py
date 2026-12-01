import asyncio
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from core.config import settings
from sqlalchemy import text
from core.database import Base, engine, SessionLocal
from routers import auth, tasks, members, teams, notifications, projects, meetings, availability
from core.security import decode_token, get_current_user
from models.models import User as UserModel
from services.authz import require_project
from pathlib import Path
import json
import logging
import os
import time
import uuid
from contextvars import ContextVar

Base.metadata.create_all(bind=engine)

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("taky")
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

app = FastAPI(title="Taky API", version="2.0.0")


@app.on_event("startup")
async def run_database_migrations():
    alembic_config = Config(str(Path(__file__).resolve().parent / "alembic.ini"))
    command.upgrade(alembic_config, "head")


@app.middleware("http")
async def request_logging(request, call_next):
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_var.set(rid)
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            json.dumps(
                {
                    "event": "request_error",
                    "request_id": rid,
                    "method": request.method,
                    "path": request.url.path,
                }
            )
        )
        request_id_var.reset(token)
        raise
    logger.info(
        json.dumps(
            {
                "event": "request",
                "request_id": rid,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
        )
    )
    response.headers["X-Request-ID"] = rid
    request_id_var.reset(token)
    return response

if not os.path.exists(settings.UPLOAD_DIR):
    os.makedirs(settings.UPLOAD_DIR)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(members.router)
app.include_router(teams.router)
app.include_router(projects.router)
app.include_router(notifications.router)
app.include_router(meetings.router)
app.include_router(availability.router)

from core.rate_limit import RateLimiter

# Limites simples por IP. Em multiplas instancias, trocar por Redis.
_login_limiter = RateLimiter(limit=8, window_seconds=60)
_refresh_limiter = RateLimiter(limit=30, window_seconds=60)
_password_limiter = RateLimiter(limit=5, window_seconds=300)
_RATE_LIMITS = {
    "/auth/token": _login_limiter,
    "/auth/refresh": _refresh_limiter,
    "/auth/forgot-password": _password_limiter,
    "/auth/reset-password": _password_limiter,
}


@app.middleware("http")
async def rate_limit_requests(request, call_next):
    limiter = _RATE_LIMITS.get(request.url.path)
    if limiter:
        client = request.client.host if request.client else "unknown"
        allowed, retry_after = limiter.check(f"{client}:{request.url.path}")
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Muitas tentativas. Tente novamente em instantes."},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)


from core.websocket import manager

@app.on_event("startup")
async def capture_event_loop():
    # Usado para enviar notificacoes a partir de endpoints sincronos.
    manager.loop = asyncio.get_running_loop()


def _authenticate_ws_user(token: str, db, project_id: int | None = None):
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Token inválido")
    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise HTTPException(status_code=401, detail="Token inválido")
    user = db.query(UserModel).filter(UserModel.email == subject).first()
    if not user:
        raise HTTPException(status_code=401, detail="Usuário não encontrado")
    if project_id is not None:
        require_project(db, user, project_id)
    return user


@app.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket, token: str = Query(default="")):
    try:
        with SessionLocal() as db:
            user = _authenticate_ws_user(token, db)
            user_id = user.id
    except HTTPException as exc:
        await websocket.close(code=4401 if exc.status_code == 401 else 4403)
        return
    await manager.connect_user(websocket, user_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_user(websocket, user_id)


@app.websocket("/ws/projects/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: int,
):
    await websocket.accept()
    try:
        auth_message = await asyncio.wait_for(websocket.receive_json(), timeout=5)
        if not isinstance(auth_message, dict) or not isinstance(auth_message.get("token"), str):
            raise HTTPException(status_code=401, detail="Token inválido")
        payload = decode_token(auth_message["token"])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Token inválido")
        subject = payload.get("sub")
        if not isinstance(subject, str):
            raise HTTPException(status_code=401, detail="Token inválido")
        with SessionLocal() as db:
            user = db.query(UserModel).filter(UserModel.email == subject).first()
            if not user:
                raise HTTPException(status_code=401, detail="Usuário não encontrado")
            require_project(db, user, project_id)
    except asyncio.TimeoutError:
        await websocket.close(code=4408)
        return
    except WebSocketDisconnect:
        return
    except ValueError:
        await websocket.close(code=4401)
        return
    except HTTPException as exc:
        await websocket.close(code=4401 if exc.status_code == 401 else 4403)
        return

    manager.register(websocket, project_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, project_id)

@app.get("/health", tags=["health"])
async def health():
    """Health check usado pelo Render (verifica API e conexao com o banco)."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception:
        return JSONResponse(status_code=503, content={"status": "error"})


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

@app.get("/{full_path:path}")
async def serve_frontend(full_path: str = ""):
    path = full_path or "index.html"
    dist_root = FRONTEND_DIST.resolve()
    file = (dist_root / path).resolve()
    try:
        file.relative_to(dist_root)
    except ValueError:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if file.is_file():
        if path.startswith("assets/"):
            cache = "public, max-age=31536000, immutable"
        elif file.suffix in {".png", ".svg", ".ico"}:
            cache = "public, max-age=3600"
        else:
            cache = "no-cache"
        return FileResponse(file, headers={"Cache-Control": cache})
    spa = FRONTEND_DIST / "index.html"
    if spa.exists():
        return FileResponse(
            spa, media_type="text/html", headers={"Cache-Control": "no-cache"}
        )
    return JSONResponse({"detail": "Not Found"}, status_code=404)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
