from collections.abc import Iterator
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

BASE = "/api/v1/growth"


def make_client(
    environment: ApiEnvironment = ApiEnvironment.TEST, *, growth: bool = True
) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=environment, growth=growth),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        client.app.state.engine = engine  # type: ignore[attr-defined]
        yield client
    engine.dispose()


def who(role: str, actor: str) -> dict[str, str]:
    return {"X-Growth-Role": role, "X-Growth-Actor": actor}


ME = who("member", "member-a")
OTHER = who("member", "member-b")
ADMIN = who("admin", "admin-1")


def body(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "supportMode": "challenge",
        "focus": ["レビューの観点を増やす（合成）"],
        "experiences": ["小さな機能の追加（合成）"],
        "chosenOpportunities": ["社内勉強会に参加する（合成）"],
    }
    return {**base, **changes}
