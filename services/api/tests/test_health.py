from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app, create_app
from app.settings import ApiEnvironment, ApiSettings


def test_health_returns_minimal_healthy_response() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def _app_with(engine: Engine) -> TestClient:
    application = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    return TestClient(application)


def test_ready_answers_ok_when_the_database_answers() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with _app_with(engine) as client:
        response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    engine.dispose()


def test_ready_answers_503_and_nothing_more_when_the_database_is_gone(tmp_path: Path) -> None:
    # A database file in a folder that does not exist cannot be opened.
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'missing' / 'gone.db'}")
    with _app_with(engine) as client:
        response = client.get("/health/ready")
        assert client.get("/health").status_code == 200
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "gone.db" not in response.text
    engine.dispose()
