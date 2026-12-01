from pydantic import BaseModel, computed_field, field_validator
from typing import List, Optional, ForwardRef
from datetime import datetime
import re

class TimeLogBase(BaseModel):
    time_spent: float
    description: Optional[str] = None

class TimeLogCreate(TimeLogBase):
    pass

class TimeLogResponse(TimeLogBase):
    id: int
    task_id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class TaskBase(BaseModel):
    title: str
    description: str
    status: str
    priority: str = "medium"
    tags: str = ""
    due_date: Optional[datetime] = None
    user_id: Optional[int] = None
    project_id: int
    parent_id: Optional[int] = None

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v):
        if v not in ("low", "medium", "high"):
            raise ValueError("Prioridade deve ser baixa, média ou alta")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        if v not in ("todo", "in_progress", "blocked", "done"):
            raise ValueError("Status inválido")
        return v

class TaskCreate(TaskBase):
    pass

class CommentBase(BaseModel):
    content: str
    user_id: int

class Comment(CommentBase):
    id: int
    task_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class TaskFileResponse(BaseModel):
    id: int
    filename: str
    file_path: str
    file_type: str
    created_at: datetime

    class Config:
        from_attributes = True

class TaskHistoryResponse(BaseModel):
    id: int
    action: str
    created_at: datetime

    class Config:
        from_attributes = True

class Task(TaskBase):
    id: int
    created_at: datetime
    creator_id: Optional[int] = None
    comments: List[Comment] = []
    files: List[TaskFileResponse] = []
    history: List[TaskHistoryResponse] = []
    timelogs: List[TimeLogResponse] = []
    subtasks: List['Task'] = []

    @computed_field
    @property
    def time_spent(self) -> float:
        if not self.timelogs:
            return 0.0
        return round(sum(tl.time_spent for tl in self.timelogs), 2)

    class Config:
        from_attributes = True

Task.model_rebuild()

class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    avatar: str = ""
    invite_token: Optional[str] = None

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("A senha deve ter pelo menos 8 caracteres")
        if not re.search(r"[A-Z]", v):
            raise ValueError("A senha deve conter uma letra maiúscula")
        if not re.search(r"[a-z]", v):
            raise ValueError("A senha deve conter uma letra minúscula")
        if not re.search(r"\d", v):
            raise ValueError("A senha deve conter um número")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+]", v):
            raise ValueError("A senha deve conter um caractere especial")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", v):
            raise ValueError("Formato de e-mail inválido")
        return v

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    avatar: Optional[str] = None

class TeamMemberResponse(BaseModel):
    id: int
    user_id: int
    team_id: int
    role: str
    created_at: datetime

    class Config:
        from_attributes = True

class User(BaseModel):
    id: int
    name: str
    email: str
    role: str
    avatar: str
    team_memberships: List[TeamMemberResponse] = []

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    user: User

class RefreshRequest(BaseModel):
    # Opcional: o cliente web usa o cookie HttpOnly.

    refresh_token: Optional[str] = None

class TeamBase(BaseModel):
    name: str

class TeamCreate(TeamBase):
    pass

class Team(TeamBase):
    id: int
    owner_id: int
    members: List[TeamMemberResponse] = []

    class Config:
        from_attributes = True

class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    team_id: int

class ProjectCreate(ProjectBase):
    pass

class Project(ProjectBase):
    id: int
    created_at: datetime
    tasks: List[Task] = []

    class Config:
        from_attributes = True

class InviteCreate(BaseModel):
    pass

class InviteResponse(BaseModel):
    token: str
    expires_at: datetime
    invite_url: str

class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    token: str
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("A senha deve ter pelo menos 8 caracteres")
        if not re.search(r"[A-Z]", v):
            raise ValueError("A senha deve conter uma letra maiúscula")
        if not re.search(r"[a-z]", v):
            raise ValueError("A senha deve conter uma letra minúscula")
        if not re.search(r"\d", v):
            raise ValueError("A senha deve conter um número")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+]", v):
            raise ValueError("A senha deve conter um caractere especial")
        return v

class NotificationResponse(BaseModel):
    id: int
    user_id: int
    actor_id: Optional[int] = None
    type: str
    message: str
    task_id: Optional[int] = None
    read: int
    created_at: datetime

    class Config:
        from_attributes = True


class MeetingParticipantResponse(BaseModel):
    id: Optional[int] = None
    name: str
    email: str

    class Config:
        from_attributes = True


class MeetingParticipantInput(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    email: Optional[str] = None


class MeetingResponse(BaseModel):
    id: int
    title: str
    starts_at: datetime
    duration_minutes: int
    description: Optional[str] = None
    creator_id: int
    team_id: Optional[int] = None
    participants: List[MeetingParticipantResponse] = []

    class Config:
        from_attributes = True


class MeetingCreate(BaseModel):
    title: str
    starts_at: datetime
    duration_minutes: int = 30
    # Participantes podem ser usuarios do sistema ou convidados externos (nome/e-mail).
    participants: List[MeetingParticipantInput] = []
    participant_ids: List[int] = []
    description: Optional[str] = None
    team_id: Optional[int] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Informe um título")
        return v

    @field_validator("duration_minutes")
    @classmethod
    def validate_duration(cls, v: int) -> int:
        if not 5 <= v <= 480:
            raise ValueError("A duração deve estar entre 5 e 480 minutos")
        return v


class AvailabilityInput(BaseModel):
    weekday: int
    start_time: str
    end_time: str
    slot_minutes: int = 30


class AvailabilityResponse(BaseModel):
    id: int
    weekday: int
    start_time: str
    end_time: str
    slot_minutes: int

    class Config:
        from_attributes = True


class AvailableSlot(BaseModel):
    start: datetime
    label: str
