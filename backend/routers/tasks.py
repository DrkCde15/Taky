from fastapi import APIRouter, Depends, Query, UploadFile, File, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import secrets
from core.database import get_db
from core.security import get_current_user
from core.config import settings
from schemas.schemas import TaskCreate, Task, Comment, CommentBase
from services import task_service, notification_service
from services.authz import require_task_file
from models.models import User, TaskFile

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=List[Task])
def get_tasks(
    project_id: int,
    skip: int = 0,
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return task_service.get_all_tasks(db, project_id, current_user, skip=skip, limit=limit)


@router.post("", response_model=Task)
def create_task(
    task: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return task_service.create_task(db, task, current_user)


@router.put("/{task_id}", response_model=Task)
def update_task(
    task_id: int,
    task_update: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return task_service.update_task(db, task_id, task_update, current_user)


@router.post("/{task_id}/comments", response_model=Comment)
def add_comment(
    task_id: int,
    comment: CommentBase,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return task_service.add_comment(db, task_id, current_user, comment.content)


@router.post("/{task_id}/files")
async def upload_file(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return task_service.upload_task_file(db, task_id, file, current_user)


@router.get("/files/{file_id}")
def download_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_file = require_task_file(db, current_user, file_id)

    file_path = db_file.file_path.lstrip("/")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Arquivo não encontrado no servidor")

    return FileResponse(
        file_path,
        filename=db_file.filename,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task_service.delete_task(db, task_id, current_user)
    return {"message": "Task deleted"}


from schemas.schemas import TimeLogCreate, TimeLogResponse

@router.post("/{task_id}/timelogs", response_model=TimeLogResponse)
def add_time_log(task_id: int, timelog: TimeLogCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return task_service.add_time_log(db, task_id, current_user, timelog)

@router.get("/{task_id}/timelogs", response_model=List[TimeLogResponse])
def get_time_logs(task_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return task_service.get_time_logs(db, task_id, current_user)


@router.post("/check-due-dates")
def check_due_dates(
    db: Session = Depends(get_db),
    x_cron_secret: Optional[str] = Header(default=None),
):
    expected = settings.CRON_SECRET
    if not expected or not x_cron_secret or not secrets.compare_digest(x_cron_secret, expected):
        raise HTTPException(status_code=403, detail="Segredo de cron inválido")
    results = notification_service.check_due_date_reminders(db)
    return {"message": "Prazos verificados", "notifications_sent": results}
