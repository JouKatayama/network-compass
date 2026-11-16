from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import TsteScenarioRunRecord
from app.tste.application.views import StoredRun


class SqlAlchemyTsteRunStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, stored: StoredRun) -> None:
        self._session.add(
            TsteScenarioRunRecord(
                run_id=stored.run_id,
                dataset_id=stored.dataset_id,
                snapshot_hash=stored.run.metadata.snapshot_hash,
                created_at=stored.created_at,
                payload=stored.model_dump_json(),
            )
        )
        self._session.commit()

    def get(self, run_id: str) -> StoredRun | None:
        record = self._session.get(TsteScenarioRunRecord, run_id)
        return None if record is None else StoredRun.model_validate_json(record.payload)
