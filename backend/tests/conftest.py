import os
import tempfile

# Tem que vir antes de importar a aplicacao: core.config le o ambiente no import.
_DB_FILE = tempfile.mktemp(prefix="taky-tests-", suffix=".db")
os.environ["DATABASE_URL"] = f"sqlite:///{_DB_FILE}"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["ALLOWED_ORIGINS"] = "http://testserver"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="taky-uploads-")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402
from core.database import SessionLocal  # noqa: E402
from models.models import Project, Task, TaskFile, Team, TeamMember  # noqa: E402
from services import auth_service  # noqa: E402
from schemas.schemas import UserCreate  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    from core.database import Base, engine

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def reset_limiters():
    from main import _login_limiter, _password_limiter, _refresh_limiter

    for limiter in (_login_limiter, _refresh_limiter, _password_limiter):
        limiter._hits.clear()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def make_user(email: str, role: str = "member"):
    with SessionLocal() as db:
        user = auth_service.register_user(
            db, UserCreate(name=email.split("@")[0], email=email, password="Senha@123", role=role)
        )
        return user.id


def token_for(client, email: str) -> str:
    resp = client.post(
        "/auth/token", data={"username": email, "password": "Senha@123"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_team_with_project(db, owner_id: int, member_ids: list[int]):
    team = Team(name="Time", owner_id=owner_id)
    db.add(team)
    db.flush()
    for uid in [owner_id] + member_ids:
        db.add(TeamMember(user_id=uid, team_id=team.id, role="member"))
    project = Project(name="Projeto", team_id=team.id)
    db.add(project)
    db.flush()
    db.commit()
    return team, project


def make_task(db, project_id: int, creator_id: int, user_id: int | None = None) -> Task:
    task = Task(
        title="Tarefa",
        description="",
        status="todo",
        priority="medium",
        project_id=project_id,
        creator_id=creator_id,
        user_id=user_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task
