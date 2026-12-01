import asyncio
import json
import logging
from datetime import datetime, timedelta, date
from sqlalchemy.orm import Session
from sqlalchemy import func
from models.models import Notification, User, Task, TaskReminder
from fastapi import HTTPException, status
from utils.email import enviar_email_notificacao
from core.config import settings
from core.websocket import manager

logger = logging.getLogger(__name__)


def _build_notification_link(task_id: int = None) -> str | None:
    if task_id:
        return f"{settings.FRONTEND_URL.rstrip('/')}/tarefas?task={task_id}"
    return None


EMAIL_TYPES = {"task_assigned", "status_changed_done", "due_soon"}


def create_notification(db: Session, user_id: int, actor_id: int, type: str, message: str, task_id: int = None, send_email: bool = None):
    if user_id == actor_id:
        return
    notif = Notification(
        user_id=user_id,
        actor_id=actor_id,
        type=type,
        message=message,
        task_id=task_id,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    # Notifica em tempo real via WebSocket (sem polling no cliente).
    if manager.loop and not manager.loop.is_closed():
        payload = json.dumps(
            {
                "event": "NOTIFICATION_CREATED",
                "data": {"id": notif.id, "message": message, "type": type},
            }
        )
        asyncio.run_coroutine_threadsafe(manager.broadcast_to_user(user_id, payload), manager.loop)

    should_send = send_email if send_email is not None else (type in EMAIL_TYPES)
    if should_send:
        _send_email_notification(db, user_id, type, message, task_id)


def _send_email_notification(db: Session, user_id: int, type: str, message: str, task_id: int = None):
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.email:
            return
        link = _build_notification_link(task_id)
        enviar_email_notificacao(
            destinatario=user.email,
            nome=user.name,
            tipo_notificacao=type,
            mensagem=message,
            link=link,
        )
    except Exception as exc:
        logger.warning("Falha ao enviar e-mail de notificacao para user %s: %s", user_id, exc)


def get_user_notifications(db: Session, user_id: int) -> list[Notification]:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .all()
    )


def get_unread_count(db: Session, user_id: int) -> int:
    return db.query(Notification).filter(Notification.user_id == user_id, Notification.read == 0).count()


def mark_as_read(db: Session, notif_id: int, user_id: int) -> Notification:
    notif = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notificação não encontrada")
    notif.read = 1
    db.commit()
    db.refresh(notif)
    return notif


def mark_all_as_read(db: Session, user_id: int):
    db.query(Notification).filter(Notification.user_id == user_id, Notification.read == 0).update({"read": 1})
    db.commit()


def check_due_date_reminders(db: Session) -> dict:
    today = datetime.utcnow().date()
    seven_days = today + timedelta(days=7)
    three_days = today + timedelta(days=3)
    results = {"7d": 0, "3d": 0}

    def _send_reminder(task: Task, reminder_type: str, days_label: str) -> bool:
        if not task.user_id:
            return False
        already = db.query(TaskReminder).filter(
            TaskReminder.task_id == task.id,
            TaskReminder.type == reminder_type,
        ).first()
        if already:
            return False

        create_notification(
            db, task.user_id, None, "due_soon",
            f"A tarefa '{task.title}' vence em {days_label}",
            task.id,
            send_email=True,
        )

        reminder = TaskReminder(
            task_id=task.id,
            user_id=task.user_id,
            type=reminder_type,
        )
        db.add(reminder)
        return True

    tasks_7d = db.query(Task).filter(
        func.date(Task.due_date) == seven_days,
        Task.status != "done",
        Task.due_date.isnot(None),
    ).all()
    for task in tasks_7d:
        if _send_reminder(task, "7d_before", "7 dias"):
            results["7d"] += 1

    tasks_3d = db.query(Task).filter(
        func.date(Task.due_date) == three_days,
        Task.status != "done",
        Task.due_date.isnot(None),
    ).all()
    for task in tasks_3d:
        if _send_reminder(task, "3d_before", "3 dias"):
            results["3d"] += 1

    db.commit()
    return results
