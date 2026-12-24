"""A record that uses nothing new in v7 keeps only the fields the code before v7 knew.

The models before v7 (tag pre-ui-redesign) refuse unknown fields, so if a v7 record carried even an
empty new field, going back to that code would make every list of such records fail to load.
The field sets below were read from the models at that tag.
"""

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.dfi.domain.request import JudgmentRequest
from app.infrastructure.database import Base
from app.infrastructure.persistence.dfi import SqlAlchemyDfiRequestStore
from app.infrastructure.persistence.models import DfiRequestRecord, TsteSupportRequestRecord
from app.infrastructure.persistence.tste_person import SqlAlchemyTstePersonStore
from app.tste.domain.governance import TsteRole
from app.tste.domain.models import SupportRequest
from app.tste.domain.personal import StoredSupportRequest, SupportPurpose

SUPPORT_REQUEST_BEFORE_V7 = {
    "answered_at",
    "created_at",
    "dataset_id",
    "request",
    "requested_by_id",
    "requested_by_role",
    "run_id",
}
JUDGMENT_REQUEST_BEFORE_V7 = {
    "classification",
    "data_class",
    "decision_type",
    "due_at",
    "mode",
    "options",
    "project_ref",
    "question",
    "request_id",
    "requester_ref",
    "review_note",
    "revision",
    "risk_flags",
    "source_refs",
    "status",
    "task_ref",
}
NOW = datetime(2026, 12, 24, tzinfo=UTC)


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as s:
        yield s


def support_request(**changes: object) -> StoredSupportRequest:
    fields: dict[str, object] = {
        "request": SupportRequest(
            request_id="R1", offer_id="O1", role_id="ROLE1", hours_per_week=2
        ),
        "dataset_id": "D1",
        "requested_by_role": TsteRole.PL,
        "created_at": NOW,
    }
    return StoredSupportRequest.model_validate({**fields, **changes})


def judgment_request(**changes: object) -> JudgmentRequest:
    fields: dict[str, object] = {
        "request_id": "J1",
        "project_ref": "PRJ1",
        "requester_ref": "A1",
        "question": "Which option?",
        "decision_type": "scope_change",
        "due_at": NOW,
    }
    return JudgmentRequest.model_validate({**fields, **changes})


def stored_keys(
    session: Session, record: type[DfiRequestRecord | TsteSupportRequestRecord]
) -> set[str]:
    payload = session.scalars(select(record.payload)).one()
    return set(json.loads(payload))


def test_a_support_request_without_purpose_keeps_the_fields_known_before_v7(
    session: Session,
) -> None:
    store = SqlAlchemyTstePersonStore(session)
    store.save_request(support_request())
    assert stored_keys(session, TsteSupportRequestRecord) == SUPPORT_REQUEST_BEFORE_V7
    assert store.get_request("R1") == support_request()


def test_a_support_request_that_uses_the_new_fields_keeps_them(session: Session) -> None:
    store = SqlAlchemyTstePersonStore(session)
    used = support_request(
        purpose=SupportPurpose.REVIEW, needed_by=date(2027, 1, 8), withdrawn_at=NOW
    )
    store.save_request(used)
    assert {"purpose", "needed_by", "withdrawn_at"} <= stored_keys(
        session, TsteSupportRequestRecord
    )
    assert store.get_request("R1") == used


def test_a_judgment_request_without_purpose_keeps_the_fields_known_before_v7(
    session: Session,
) -> None:
    store = SqlAlchemyDfiRequestStore(session)
    store.save(judgment_request())
    assert stored_keys(session, DfiRequestRecord) == JUDGMENT_REQUEST_BEFORE_V7
    assert store.get("J1") == judgment_request()


def test_a_judgment_request_that_uses_the_new_fields_keeps_them(session: Session) -> None:
    store = SqlAlchemyDfiRequestStore(session)
    used = judgment_request(purpose="Pick a vendor", impact_if_undecided="The pilot slips")
    store.save(used)
    assert {"purpose", "impact_if_undecided"} <= stored_keys(session, DfiRequestRecord)
    assert store.get("J1") == used
