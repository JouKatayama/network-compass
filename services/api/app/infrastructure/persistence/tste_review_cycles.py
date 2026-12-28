from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import TsteReviewCycleRecord
from app.tste.domain.personal import StaleWriteError
from app.tste.domain.review_cycle import ReviewCycleVersion


class SqlAlchemyTsteReviewCycleStore:
    """Versions of a review cycle, appended only (ADR-024 Q-2). Standalone: no foreign keys."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_versions(self, dataset_id: str, cycle_id: str) -> tuple[ReviewCycleVersion, ...]:
        rows = self._session.scalars(
            select(TsteReviewCycleRecord)
            .where(
                TsteReviewCycleRecord.dataset_id == dataset_id,
                TsteReviewCycleRecord.cycle_id == cycle_id,
            )
            .order_by(TsteReviewCycleRecord.version)
        )
        return tuple(ReviewCycleVersion.model_validate_json(r.payload) for r in rows)

    def append(self, version: ReviewCycleVersion) -> None:
        scope = version.scope
        self._session.add(
            TsteReviewCycleRecord(
                record_key=f"{version.dataset_id}:{scope.cycle_id}:{scope.version}",
                dataset_id=version.dataset_id,
                cycle_id=scope.cycle_id,
                version=scope.version,
                created_at=version.created_at,
                payload=version.model_dump_json(),
            )
        )
        try:
            self._session.commit()
        except IntegrityError:
            # Another change made the same version first: this one was based on a stale read.
            self._session.rollback()
            raise StaleWriteError(scope.cycle_id) from None
