from datetime import datetime

from sqlalchemy import select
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

    def latest_for_dataset(self, dataset_id: str) -> StoredRun | None:
        record = self._session.scalars(
            select(TsteScenarioRunRecord)
            .where(TsteScenarioRunRecord.dataset_id == dataset_id)
            .order_by(TsteScenarioRunRecord.created_at.desc(), TsteScenarioRunRecord.run_id.desc())
            .limit(1)
        ).first()
        return None if record is None else StoredRun.model_validate_json(record.payload)

    def created_times(self, dataset_id: str) -> dict[str, datetime]:
        """Only ids and times: the run payloads are not read."""
        rows = self._session.execute(
            select(TsteScenarioRunRecord.run_id, TsteScenarioRunRecord.created_at).where(
                TsteScenarioRunRecord.dataset_id == dataset_id
            )
        )
        return {run_id: created_at for run_id, created_at in rows}
