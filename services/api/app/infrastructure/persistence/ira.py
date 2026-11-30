from collections.abc import Mapping
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.domain.effect_measurement import WINDOW_DAYS, Arm, Cell, CellKey, Cohort, Window
from app.infrastructure.persistence.models import (
    IraCounterRecord,
    IraParticipantRecord,
    IraWindowRecord,
)


def _window(row: IraWindowRecord) -> Window:
    return Window(
        person=row.pseudonym,
        arm=Arm(row.arm),
        cohort=Cohort(row.cohort),
        opened_on=row.opened_on,
        recommended=row.recommended,
        contacted=row.contacted,
    )


class SqlAlchemyIraStore:
    """Storage for ADR-019. It never commits: the caller settles each change in one transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def cohort_of_participant(self, pseudonym: str) -> Cohort | None:
        row = self._session.get(IraParticipantRecord, pseudonym)
        return None if row is None else Cohort(row.cohort)

    def add_participant(self, pseudonym: str, cohort: Cohort, at: datetime) -> bool:
        if self._session.get(IraParticipantRecord, pseudonym) is not None:
            return False
        self._session.add(
            IraParticipantRecord(pseudonym=pseudonym, cohort=cohort.value, registered_at=at)
        )
        self._session.flush()
        return True

    def remove_participant(self, pseudonym: str) -> bool:
        """Also drops an open window, which is not counted: the person withdrew."""
        self._session.execute(delete(IraWindowRecord).where(IraWindowRecord.pseudonym == pseudonym))
        removed = self._session.execute(
            delete(IraParticipantRecord).where(IraParticipantRecord.pseudonym == pseudonym)
        )
        return bool(removed.rowcount)  # type: ignore[attr-defined]

    def participants_by_cohort(self) -> dict[Cohort, int]:
        rows = self._session.execute(
            select(IraParticipantRecord.cohort, func.count()).group_by(IraParticipantRecord.cohort)
        )
        return {Cohort(cohort): count for cohort, count in rows}

    def window(self, pseudonym: str) -> Window | None:
        row = self._session.get(IraWindowRecord, pseudonym)
        return None if row is None else _window(row)

    def put_window(self, window: Window) -> None:
        row = self._session.get(IraWindowRecord, window.person)
        if row is None:
            self._session.add(
                IraWindowRecord(
                    pseudonym=window.person,
                    arm=window.arm.value,
                    cohort=window.cohort.value,
                    opened_on=window.opened_on,
                    recommended=window.recommended,
                    contacted=window.contacted,
                )
            )
        else:
            row.arm = window.arm.value
            row.cohort = window.cohort.value
            row.opened_on = window.opened_on
            row.recommended = window.recommended
            row.contacted = window.contacted
        self._session.flush()

    def due_windows(self, today: date) -> list[Window]:
        latest_open_day = today - timedelta(days=WINDOW_DAYS)
        rows = self._session.scalars(
            select(IraWindowRecord)
            .where(IraWindowRecord.opened_on <= latest_open_day)
            .order_by(IraWindowRecord.pseudonym)
        )
        return [_window(r) for r in rows]

    def count_windows(self) -> int:
        return int(self._session.scalar(select(func.count()).select_from(IraWindowRecord)) or 0)

    def delete_windows(self, pseudonyms: list[str]) -> None:
        if pseudonyms:
            self._session.execute(
                delete(IraWindowRecord).where(IraWindowRecord.pseudonym.in_(pseudonyms))
            )

    def clear(self, *, counters: bool) -> None:
        """Empty the participants and windows; the counters too only when asked."""
        self._session.execute(delete(IraWindowRecord))
        self._session.execute(delete(IraParticipantRecord))
        if counters:
            self._session.execute(delete(IraCounterRecord))

    def counters(self) -> dict[CellKey, Cell]:
        rows = self._session.scalars(select(IraCounterRecord))
        return {
            CellKey(Arm(r.arm), Cohort(r.cohort), r.period): Cell(r.persons, r.contacted)
            for r in rows
        }

    def put_counters(self, cells: Mapping[CellKey, Cell]) -> None:
        for key, cell in cells.items():
            row = self._session.get(IraCounterRecord, (key.arm.value, key.cohort.value, key.period))
            if row is None:
                self._session.add(
                    IraCounterRecord(
                        arm=key.arm.value,
                        cohort=key.cohort.value,
                        period=key.period,
                        persons=cell.persons,
                        contacted=cell.contacted,
                    )
                )
            else:
                row.persons = cell.persons
                row.contacted = cell.contacted
        self._session.flush()
