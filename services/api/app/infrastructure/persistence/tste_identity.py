from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import TsteIdentityLinkRecord


class SqlAlchemyTsteIdentityLinkStore:
    """The API only reads. Writing is for the offline command run by the data owner (ADR-016)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def person_for(self, actor_id: str) -> str | None:
        record = self._session.get(TsteIdentityLinkRecord, actor_id)
        return None if record is None else record.person_id

    # ---- the offline command only ----

    def all_links(self) -> dict[str, str]:
        rows = self._session.execute(
            select(TsteIdentityLinkRecord.actor_id, TsteIdentityLinkRecord.person_id)
        ).all()
        return {actor: person for actor, person in rows}

    def links_with_time(self) -> list[tuple[str, str, datetime]]:
        rows = self._session.execute(
            select(
                TsteIdentityLinkRecord.person_id,
                TsteIdentityLinkRecord.actor_id,
                TsteIdentityLinkRecord.created_at,
            ).order_by(TsteIdentityLinkRecord.person_id, TsteIdentityLinkRecord.actor_id)
        ).all()
        return [(person, actor, created) for person, actor, created in rows]

    def put(self, actor_id: str, person_id: str, now: datetime) -> None:
        """Add the link, or point an existing one at another person (a new pairing, a new time)."""
        self._session.merge(
            TsteIdentityLinkRecord(actor_id=actor_id, person_id=person_id, created_at=now)
        )

    def remove(self, actor_ids: list[str]) -> None:
        if actor_ids:
            self._session.execute(
                delete(TsteIdentityLinkRecord).where(TsteIdentityLinkRecord.actor_id.in_(actor_ids))
            )
