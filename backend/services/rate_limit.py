import hashlib
import math
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models.models import AuthRateLimit


def enforce_rate_limit(
    db: Session,
    request: Request,
    *,
    action: str,
    limit: int,
    window_seconds: int,
    identity: str | None = None,
) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    epoch = time.time()
    window_id = int(epoch // window_seconds)
    client_ip = request.client.host if request.client else "unknown"
    subjects = [("ip", client_ip)]
    if identity:
        subjects.append(("identity", identity.strip().lower()))

    keys = [
        hashlib.sha256(
            f"{action}:{kind}:{subject}:{window_id}".encode("utf-8")
        ).hexdigest()
        for kind, subject in subjects
    ]

    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        insert = postgresql_insert
    elif dialect == "sqlite":
        insert = sqlite_insert
    else:
        raise RuntimeError(f"Rate limiting nao suportado para o banco {dialect}")

    for key in keys:
        statement = insert(AuthRateLimit).values(
            key=key,
            request_count=1,
            created_at=now,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[AuthRateLimit.key],
            set_={
                "request_count": AuthRateLimit.request_count + 1,
                "created_at": now,
            },
        )
        db.execute(statement)

    cutoff = now - timedelta(days=1)
    db.query(AuthRateLimit).filter(AuthRateLimit.created_at < cutoff).delete(
        synchronize_session=False
    )
    counts = (
        db.query(AuthRateLimit.request_count)
        .filter(AuthRateLimit.key.in_(keys))
        .all()
    )
    db.commit()

    if any(count[0] > limit for count in counts):
        retry_after = max(1, math.ceil(window_seconds - epoch % window_seconds))
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas. Tente novamente mais tarde.",
            headers={"Retry-After": str(retry_after)},
        )
