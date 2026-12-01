"""The only door between the recommendation feed, the contact record and the effect measurement.

ADR-019, option B. It does two things for a person who agreed and was registered, and nothing at all
for anyone else or while the key or the holdout share is unset: it keeps the comparison group from
being shown recommendations, and it notes that a contact was recorded. It is given a person's id and
nothing about who they met, what was recommended or what was said. A failure here never stops the
request it sits in: recommendations are then shown and the contact is still recorded.
"""

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.effect_measurement import EffectMeasurement
from app.domain.effect_measurement import MIN_KEY_BYTES, Arm
from app.infrastructure.persistence.ira import SqlAlchemyIraStore
from app.settings import ApiSettings

log = logging.getLogger("app.measurement_gate")


def _today() -> date:
    return datetime.now(UTC).date()


class MeasurementGate:
    def __init__(
        self, settings: ApiSettings, session: Session, *, today: Callable[[], date] = _today
    ) -> None:
        self._session = session
        self._today = today
        key = settings.ira_key.encode()
        enabled = len(key) >= MIN_KEY_BYTES and settings.ira_holdout_per_mille is not None
        self._service = (
            EffectMeasurement(
                SqlAlchemyIraStore(session),
                key=key,
                holdout_per_mille=settings.ira_holdout_per_mille,
            )
            if enabled
            else None
        )

    def recommendations_for[T](self, person_id: UUID, items: Sequence[T]) -> Sequence[T]:
        """The recommendations to show: none for the comparison group, otherwise as they were."""
        if self._service is None:
            return items
        try:
            today = self._today()
            window = self._service.open_window(person_id, today)
            if window is None or not window.is_open(today):
                # Past its end: nothing is withheld or written until the operator closes it.
                return items
            if window.arm is Arm.HOLDOUT:
                self._session.commit()
                return ()
            if items:
                self._service.record_recommendation(person_id, today)
            self._session.commit()
            return items
        except Exception as error:
            self._session.rollback()
            log.warning("effect measurement skipped: %s", type(error).__name__)
            return items

    def note_contact(self, person_id: UUID) -> None:
        if self._service is None:
            return
        try:
            if self._service.record_contact(person_id, self._today()):
                self._session.commit()
        except Exception as error:
            self._session.rollback()
            log.warning("effect measurement skipped: %s", type(error).__name__)
