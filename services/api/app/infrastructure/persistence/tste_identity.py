from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import TsteIdentityLinkRecord


class SqlAlchemyTsteIdentityLinkStore:
    """Read-only here. The links are kept by the data owner (HR side), never by the person."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def person_for(self, actor_id: str) -> str | None:
        record = self._session.get(TsteIdentityLinkRecord, actor_id)
        return None if record is None else record.person_id
