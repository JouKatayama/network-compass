"""FR-TSTE-09.11: a decision and the confirmation that comes with it are stored together, or
neither."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.infrastructure.persistence.models import TsteConfirmationRecord, TsteDecisionRecord
from app.infrastructure.persistence.tste_decisions import SqlAlchemyTsteDecisionStore
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from app.tste.domain.decision import ConfirmationRecord, DecisionRecord
from tests.tste.test_decisions import decide, new_run, scenario


@pytest.fixture
def engine() -> Iterator[Engine]:
    db = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db)
    yield db
    db.dispose()


def _recommended(engine: Engine) -> tuple[DecisionRecord, ConfirmationRecord]:
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        run = new_run(client)
        chosen = scenario(run, "balanced")
        created = decide(
            client, run["runId"], {"kind": "recommend", "scenarioId": chosen["scenarioId"]}
        )
        assert created.status_code == 201, created.text
    with Session(engine) as session:
        decision = DecisionRecord.model_validate_json(
            session.scalars(select(TsteDecisionRecord.payload)).one()
        )
        confirmation = ConfirmationRecord.model_validate_json(
            session.scalars(select(TsteConfirmationRecord.payload)).one()
        )
    return decision, confirmation


def test_a_recommendation_stores_its_own_confirmation_with_it(engine: Engine) -> None:
    decision, confirmation = _recommended(engine)
    assert confirmation.decision_id == decision.decision_id
    assert confirmation.slot == "pl"


def test_when_the_confirmation_cannot_be_stored_the_decision_is_not_kept(engine: Engine) -> None:
    decision, confirmation = _recommended(engine)
    again = decision.model_copy(update={"decision_id": "decision-second"})
    # Its confirmation reuses an id already stored, so the commit fails.
    clash = confirmation.model_copy(update={"decision_id": again.decision_id})

    with Session(engine) as session:
        with pytest.raises(IntegrityError):
            SqlAlchemyTsteDecisionStore(session).save_decision(again, (clash,))
        session.rollback()
        assert session.get(TsteDecisionRecord, "decision-second") is None
        assert len(session.scalars(select(TsteConfirmationRecord)).all()) == 1
