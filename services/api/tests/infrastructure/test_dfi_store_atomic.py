"""FR-DFI-01.12: a moved judgment request and its history entry are stored together, or neither."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.dfi.domain.enums import JudgmentStatus
from app.dfi.domain.flow import submit
from app.infrastructure.database import Base
from app.infrastructure.persistence import dfi as dfi_store
from app.infrastructure.persistence.dfi import SqlAlchemyDfiEventStore, SqlAlchemyDfiRequestStore
from app.infrastructure.persistence.models import DfiEventRecord
from tests.dfi.support import NOW, POLICY, REQUESTER, draft


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with sessionmaker(engine, expire_on_commit=False)() as db:
        yield db
    engine.dispose()


def test_the_new_state_and_its_history_entry_are_stored_in_one_commit(session: Session) -> None:
    requests = SqlAlchemyDfiRequestStore(session)
    requests.save(draft())
    moved = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=NOW)

    requests.save_moved(moved.request, moved.event)

    stored = requests.get("req-1")
    assert stored is not None and stored.status is JudgmentStatus.PENDING_REVIEW
    assert SqlAlchemyDfiEventStore(session).list_for("req-1") == (moved.event,)


def test_when_the_history_entry_cannot_be_stored_the_state_does_not_move(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = SqlAlchemyDfiRequestStore(session)
    requests.save(draft())
    session.add(DfiEventRecord(event_id="taken", request_id="req-1", occurred_at=NOW, payload="{}"))
    session.commit()
    moved = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=NOW)
    # The history entry collides with one already stored, so the commit fails.
    monkeypatch.setattr(
        dfi_store,
        "_event_record",
        lambda request_id, event: DfiEventRecord(
            event_id="taken", request_id=request_id, occurred_at=NOW, payload="{}"
        ),
    )

    with pytest.raises(IntegrityError):
        requests.save_moved(moved.request, moved.event)
    session.rollback()

    stored = requests.get("req-1")
    assert stored is not None and stored.status is JudgmentStatus.DRAFT
    assert len(session.scalars(select(DfiEventRecord)).all()) == 1
