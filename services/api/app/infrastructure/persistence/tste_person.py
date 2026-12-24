from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import (
    TsteRoleCardRecord,
    TsteSharedPreferenceRecord,
    TsteSupportOfferRecord,
    TsteSupportRequestRecord,
)
from app.tste.domain.models import RoleRequirement, SharedPreference, SupportOffer
from app.tste.domain.personal import PersonInputs, StoredSupportRequest


def _now() -> datetime:
    return datetime.now(UTC)


# Fields a support request gained in v7 (UI-27). Left out of the record while empty, so the code
# from before v7 (tag pre-ui-redesign), whose models refuse unknown fields, can still read it.
ADDED_IN_V7_REQUEST = ("purpose", "needed_by", "withdrawn_at")


class SqlAlchemyTstePersonStore:
    """Person-declared inputs. Standalone tables: no foreign keys into relationship data."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def load_inputs(self, dataset_id: str) -> PersonInputs:
        prefs = self._session.scalars(
            select(TsteSharedPreferenceRecord)
            .where(TsteSharedPreferenceRecord.dataset_id == dataset_id)
            .order_by(TsteSharedPreferenceRecord.record_key)
        )
        offers = self._session.scalars(
            select(TsteSupportOfferRecord)
            .where(TsteSupportOfferRecord.dataset_id == dataset_id)
            .order_by(TsteSupportOfferRecord.offer_id)
        )
        cards = self._session.scalars(
            select(TsteRoleCardRecord)
            .where(TsteRoleCardRecord.dataset_id == dataset_id)
            .order_by(TsteRoleCardRecord.record_key)
        )
        return PersonInputs(
            roles=tuple(RoleRequirement.model_validate_json(r.payload) for r in cards),
            preferences=tuple(SharedPreference.model_validate_json(r.payload) for r in prefs),
            offers=tuple(SupportOffer.model_validate_json(r.payload) for r in offers),
            requests=tuple(
                s.request for s in self.list_requests(dataset_id) if s.withdrawn_at is None
            ),
        )

    def save_preference(self, dataset_id: str, preference: SharedPreference) -> None:
        key = f"{dataset_id}:{preference.person_id}"
        record = self._session.get(TsteSharedPreferenceRecord, key)
        if record is None:
            record = TsteSharedPreferenceRecord(record_key=key, dataset_id=dataset_id)
            self._session.add(record)
        record.updated_at = _now()
        record.payload = preference.model_dump_json()
        self._session.commit()

    def save_role_card(self, dataset_id: str, role: RoleRequirement) -> None:
        key = f"{dataset_id}:{role.role_id}"
        record = self._session.get(TsteRoleCardRecord, key)
        if record is None:
            record = TsteRoleCardRecord(record_key=key, dataset_id=dataset_id)
            self._session.add(record)
        record.updated_at = _now()
        record.payload = role.model_dump_json()
        self._session.commit()

    def save_offer(self, dataset_id: str, offer: SupportOffer) -> None:
        record = self._session.get(TsteSupportOfferRecord, offer.offer_id)
        if record is None:
            record = TsteSupportOfferRecord(offer_id=offer.offer_id, dataset_id=dataset_id)
            self._session.add(record)
        record.updated_at = _now()
        record.payload = offer.model_dump_json()
        self._session.commit()

    def save_request(self, stored: StoredSupportRequest) -> None:
        record = self._session.get(TsteSupportRequestRecord, stored.request.request_id)
        if record is None:
            record = TsteSupportRequestRecord(
                request_id=stored.request.request_id, dataset_id=stored.dataset_id
            )
            self._session.add(record)
        record.updated_at = _now()
        record.payload = stored.model_dump_json(
            exclude={name for name in ADDED_IN_V7_REQUEST if getattr(stored, name) is None}
        )
        self._session.commit()

    def get_request(self, request_id: str) -> StoredSupportRequest | None:
        record = self._session.get(TsteSupportRequestRecord, request_id)
        return None if record is None else StoredSupportRequest.model_validate_json(record.payload)

    def list_requests(self, dataset_id: str) -> tuple[StoredSupportRequest, ...]:
        rows = self._session.scalars(
            select(TsteSupportRequestRecord)
            .where(TsteSupportRequestRecord.dataset_id == dataset_id)
            .order_by(TsteSupportRequestRecord.request_id)
        )
        return tuple(StoredSupportRequest.model_validate_json(r.payload) for r in rows)
