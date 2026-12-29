"""FR-GRW-03.7: a support mode this version does not know is read as not chosen, not a 500."""

from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.infrastructure.database import Base
from app.infrastructure.persistence.growth import SqlAlchemyGrowthProfileStore
from app.infrastructure.persistence.models import GrowthProfileRecord


def test_an_unknown_support_mode_reads_as_not_chosen() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    at = datetime(2026, 12, 1, tzinfo=UTC)
    with Session(engine) as session:
        session.add(
            GrowthProfileRecord(
                actor_id="member-demo-01",
                support_mode="something_newer",
                focus='["読みやすい設計書"]',
                experiences="[]",
                chosen_opportunities="[]",
                created_at=at,
                updated_at=at,
            )
        )
        session.commit()
        profile = SqlAlchemyGrowthProfileStore(session).get("member-demo-01")
    assert profile is not None
    assert profile.support_mode is None
    assert profile.focus == ("読みやすい設計書",)
    engine.dispose()
