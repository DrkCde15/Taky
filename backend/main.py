import asyncio
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from core.config import settings
from sqlalchemy import text
from core.database import Base, engine, SessionLocal
from routers import auth, tasks, members, teams, notifications, projects
from core.security import decode_token, get_current_user
from models.models import User as UserModel
from services.authz import require_project
from pathlib import Path
import os

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Taky API", version="2.0.0")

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

from core.websocket import manager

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
        return FileResponse(file)
    spa = FRONTEND_DIST / "index.html"
    if spa.exists():
        return FileResponse(spa, media_type="text/html")
    return JSONResponse({"detail": "Not Found"}, status_code=404)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
