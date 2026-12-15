from collections.abc import Iterator
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

BASE = "/api/v1/journal"


def make_client(
    environment: ApiEnvironment = ApiEnvironment.TEST, *, journal: bool = True
) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=environment, journal=journal),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        client.app.state.engine = engine  # type: ignore[attr-defined]
        yield client
    engine.dispose()


def who(role: str, actor: str) -> dict[str, str]:
    return {"X-Journal-Role": role, "X-Journal-Actor": actor}


ME = who("member", "member-a")
OTHER = who("member", "member-b")
ADMIN = who("admin", "admin-1")


def body(learned: str = "テストの書き方を学んだ（合成）", **changes: Any) -> dict[str, Any]:
    return {"entryOn": "2026-12-10", "learned": learned, **changes}
