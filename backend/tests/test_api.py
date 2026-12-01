from pathlib import Path

from models.models import TaskFile, User

from conftest import (
    auth_header,
    make_task,
    make_team_with_project,
    make_user,
    token_for,
)


def test_register_login_refresh_me(client):
    user_id = make_user("fluxo@example.com")
    assert isinstance(user_id, int)

    resp = client.post(
        "/auth/token", data={"username": "fluxo@example.com", "password": "Senha@123"}
    )
    assert resp.status_code == 200
    body = resp.json()
    token = body["access_token"]
    assert body["user"]["id"] == user_id

    me = client.get("/auth/me", headers=auth_header(token))
    assert me.status_code == 200
    assert me.json()["email"] == "fluxo@example.com"

    # O refresh usa somente o cookie HttpOnly.
    refresh = client.post("/auth/refresh")
    assert refresh.status_code == 200
    assert refresh.json()["access_token"]


def test_admin_sees_all_tasks_and_member_only_own(client, db):
    admin_id = make_user("admin@example.com")  # primeiro usuario vira admin
    member_id = make_user("member@example.com")
    outsider_id = make_user("outsider@example.com")
    _, project = make_team_with_project(db, admin_id, [member_id])

    make_task(db, project.id, admin_id, member_id)
    make_task(db, project.id, member_id, member_id)

    admin_token = token_for(client, "admin@example.com")
    member_token = token_for(client, "member@example.com")
    outsider_token = token_for(client, "outsider@example.com")

    admin_tasks = client.get(
        f"/tasks?project_id={project.id}", headers=auth_header(admin_token)
    )
    assert admin_tasks.status_code == 200
    assert len(admin_tasks.json()) == 2

    member_tasks = client.get(
        f"/tasks?project_id={project.id}", headers=auth_header(member_token)
    )
    assert len(member_tasks.json()) == 2  # atribuida a ele + criada por ele

    denied = client.get(
        f"/tasks?project_id={project.id}", headers=auth_header(outsider_token)
    )
    assert denied.status_code == 403


def test_file_idor_is_blocked(client, db, tmp_path):
    owner_id = make_user("owner@example.com")
    outsider_id = make_user("outsider2@example.com")
    _, project = make_team_with_project(db, owner_id, [])
    task = make_task(db, project.id, owner_id, owner_id)

    uploads = Path("uploads")
    uploads.mkdir(exist_ok=True)
    path = uploads / "anexo_test.txt"
    path.write_text("segredo")
    db_file = TaskFile(
        task_id=task.id,
        filename="anexo.txt",
        file_path=f"/uploads/{path.name}",
        file_type="text/plain",
    )
    db.add(db_file)
    db.commit()
    db.refresh(db_file)

    outsider_token = token_for(client, "outsider2@example.com")
    resp = client.get(
        f"/tasks/files/{db_file.id}", headers=auth_header(outsider_token)
    )
    assert resp.status_code == 403

    owner_token = token_for(client, "owner@example.com")
    allowed = client.get(f"/tasks/files/{db_file.id}", headers=auth_header(owner_token))
    assert allowed.status_code == 200
    assert allowed.text == "segredo"
    path.unlink(missing_ok=True)


def test_comment_requires_membership(client, db):
    owner_id = make_user("owner3@example.com")
    outsider_id = make_user("outsider3@example.com")
    _, project = make_team_with_project(db, owner_id, [])
    task = make_task(db, project.id, owner_id, owner_id)

    token = token_for(client, "outsider3@example.com")
    resp = client.post(
        f"/tasks/{task.id}/comments",
        json={"content": "intruso", "user_id": outsider_id},
        headers=auth_header(token),
    )
    assert resp.status_code == 403


def test_notification_websocket_receives_event(client, db):
    from services import task_service

    owner_id = make_user("wsowner@example.com")
    target_id = make_user("wstarget@example.com")
    _, project = make_team_with_project(db, owner_id, [target_id])
    task = make_task(db, project.id, owner_id, target_id)

    token = token_for(client, "wstarget@example.com")
    with client.websocket_connect(f"/ws/notifications?token={token}") as socket:
        owner = db.query(User).filter(User.id == owner_id).first()
        task_service.add_comment(db, task.id, owner, "olá")
        message = socket.receive_json()
        assert message["event"] == "NOTIFICATION_CREATED"
        assert message["data"]["type"] == "new_comment"


def test_meeting_create_list_and_delete(client, db):
    owner_id = make_user("meetowner@example.com")
    member_id = make_user("meetmember@example.com")
    make_team_with_project(db, owner_id, [member_id])
    token = token_for(client, "meetowner@example.com")
    headers = auth_header(token)

    resp = client.post(
        "/meetings",
        json={
            "title": "Daily",
            "starts_at": "2026-12-05T09:00:00",
            "duration_minutes": 30,
            "participant_ids": [member_id],
            "description": "Pauta da semana",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    meeting = resp.json()
    participant_ids = {p["id"] for p in meeting["participants"]}
    assert owner_id in participant_ids and member_id in participant_ids

    listing = client.get(
        "/meetings?from=2026-12-01&to=2026-12-31", headers=headers
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    other_month = client.get(
        "/meetings?from=2027-01-01&to=2027-01-31", headers=headers
    )
    assert other_month.json() == []

    deleted = client.delete(f"/meetings/{meeting['id']}", headers=headers)
    assert deleted.status_code == 200


def test_only_creator_can_delete_meeting(client, db):
    owner_id = make_user("delowner@example.com")
    member_id = make_user("delmember@example.com")
    make_team_with_project(db, owner_id, [member_id])
    owner_token = token_for(client, "delowner@example.com")
    member_token = token_for(client, "delmember@example.com")

    created = client.post(
        "/meetings",
        json={"title": "Privada", "starts_at": "2026-12-05T09:00:00"},
        headers=auth_header(owner_token),
    ).json()

    denied = client.delete(
        f"/meetings/{created['id']}", headers=auth_header(member_token)
    )
    assert denied.status_code == 403


def test_any_user_can_create_meeting_with_external_guest(client, db):
    make_user("meetinglonely@example.com")
    token = token_for(client, "meetinglonely@example.com")
    resp = client.post(
        "/meetings",
        json={
            "title": "Solo",
            "starts_at": "2026-12-05T09:00:00",
            "participants": [
                {"name": "Convidado", "email": "convidado@empresa.com"}
            ],
        },
        headers=auth_header(token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["team_id"] is None
    guests = [p for p in body["participants"] if p["id"] is None]
    assert any(p["email"] == "convidado@empresa.com" for p in guests)

    listing = client.get("/meetings", headers=auth_header(token))
    assert len(listing.json()) == 1


def test_availability_slots_and_conflict(client, db):
    make_user("slotowner@example.com")
    token = token_for(client, "slotowner@example.com")
    headers = auth_header(token)

    saved = client.put(
        "/availability",
        json=[
            {
                "weekday": 1,  # terca-feira (2026-12-15)
                "start_time": "09:00",
                "end_time": "11:00",
                "slot_minutes": 30,
            }
        ],
        headers=headers,
    )
    assert saved.status_code == 200, saved.text

    slots = client.get(
        "/meetings/available-slots?day=2026-12-15&duration=30", headers=headers
    )
    assert slots.status_code == 200
    assert [s["label"] for s in slots.json()] == ["09:00", "09:30", "10:00", "10:30"]

    occupied = client.post(
        "/meetings",
        json={
            "title": "Ocupado",
            "starts_at": "2026-12-15T09:00:00",
            "duration_minutes": 30,
        },
        headers=headers,
    )
    assert occupied.status_code == 201

    remaining = client.get(
        "/meetings/available-slots?day=2026-12-15&duration=30", headers=headers
    )
    assert [s["label"] for s in remaining.json()] == ["09:30", "10:00", "10:30"]

    conflict = client.post(
        "/meetings",
        json={
            "title": "Conflito",
            "starts_at": "2026-12-15T09:00:00",
            "duration_minutes": 30,
        },
        headers=headers,
    )
    assert conflict.status_code == 409


def test_system_admin_can_remove_member_without_owning_team(client, db):
    admin_id = make_user("sysadmin@example.com")  # primeiro usuario: admin do sistema
    other_owner_id = make_user("otherowner@example.com")
    member_id = make_user("removable@example.com")
    make_team_with_project(db, other_owner_id, [member_id])

    token = token_for(client, "sysadmin@example.com")
    resp = client.delete(
        f"/members/{member_id}", headers=auth_header(token)
    )
    assert resp.status_code == 200, resp.text


def test_rate_limit_on_login(client):
    for _ in range(8):
        client.post(
            "/auth/token", data={"username": "ningu@example.com", "password": "errada"}
        )
    resp = client.post(
        "/auth/token", data={"username": "ningu@example.com", "password": "errada"}
    )
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers
