from typing import Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session
from models.models import Project, Task, TaskFile, TeamMember, User


def is_system_admin(user: User) -> bool:
    return user.role == "admin"


def get_membership(db: Session, user: User, team_id: int) -> Optional[TeamMember]:
    return (
        db.query(TeamMember)
        .filter(TeamMember.user_id == user.id, TeamMember.team_id == team_id)
        .first()
    )

def require_project(db: Session, user: User, project_id: int) -> Project:
    """Garante que o usuario pertence a equipe do projeto."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    if not get_membership(db, user, project.team_id):
        raise HTTPException(status_code=403, detail="Você não tem acesso a este projeto")
    return project

def require_task(db: Session, user: User, task_id: int) -> Task:
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    require_project(db, user, task.project_id)
    return task

def require_task_file(db: Session, user: User, file_id: int) -> TaskFile:
    db_file = db.query(TaskFile).filter(TaskFile.id == file_id).first()
    if not db_file:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    require_task(db, user, db_file.task_id)
    return db_file