from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import (
    TsteIdempotencyRecord,
    TsteRoleCardRecord,
    TsteSharedPreferenceRecord,
    TsteSupportOfferRecord,
    TsteSupportRequestRecord,
)
from app.tste.domain.models import RoleRequirement, SharedPreference, SupportOffer
from app.tste.domain.personal import (
    PersonInputs,
    RetryReceipt,
    StaleWriteError,
    StoredSupportRequest,
)


def _now() -> datetime:
    return datetime.now(UTC)


# Fields a support request gained in v7 (UI-27). Left out of the record while empty, so the code
# from before v7 (tag pre-ui-redesign), whose models refuse unknown fields, can still read it.
ADDED_IN_V7_REQUEST = ("purpose", "needed_by", "withdrawn_at")
# The same for the fields ADR-024 added (v10). Left out while empty, for the same reason.
ADDED_IN_V10_REQUEST = (
    "revoked_at",
    "slot",
    "slot_confirmed_at",
    "answer_by",
    "valid_until",
    "revision",
)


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
            # Withdrawn, revoked and expired requests hold no hours and reach no engine. Read
            # again on every load, so a request that expired since it was saved is let go too.
            requests=tuple(
                s.request for s in self.list_requests(dataset_id) if s.holds_hours(_now())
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

    def save_request(
        self, stored: StoredSupportRequest, receipt: RetryReceipt | None = None
    ) -> None:
        """Save a request, refusing the write if the row changed since it was read.

        ``stored.current_revision`` is the revision being written; the row must still hold the one
        before it. The retry receipt, if any, is saved in the same commit, so the two are never
        saved apart.
        """
        now = _now()
        payload = stored.model_dump_json(
            exclude={
                name
                for name in (*ADDED_IN_V7_REQUEST, *ADDED_IN_V10_REQUEST)
                if getattr(stored, name) is None
            }
        )
        request_id = stored.request.request_id
        if self._session.get(TsteSupportRequestRecord, request_id) is None:
            if stored.current_revision != 1:
                raise StaleWriteError(request_id)
            self._session.add(
                TsteSupportRequestRecord(
                    request_id=request_id,
                    dataset_id=stored.dataset_id,
                    updated_at=now,
                    payload=payload,
                    revision=1,
                )
            )
        else:
            result = self._session.execute(
                update(TsteSupportRequestRecord)
                .where(
                    TsteSupportRequestRecord.request_id == request_id,
                    TsteSupportRequestRecord.revision == stored.current_revision - 1,
                )
                .values(payload=payload, revision=stored.current_revision, updated_at=now)
                .execution_options(synchronize_session="fetch")
            )
            if getattr(result, "rowcount", 0) != 1:
                self._session.rollback()
                raise StaleWriteError(request_id)
        if receipt is not None:
            self._session.add(
                TsteIdempotencyRecord(
                    key_hash=receipt.key_hash,
                    operation=receipt.operation,
                    body_hash=receipt.body_hash,
                    target_id=receipt.target_id,
                    created_at=now,
                )
            )
        try:
            self._session.commit()
        except IntegrityError:
            # Two writes raced for the same new id or retry key: the other one won.
            self._session.rollback()
            raise StaleWriteError(request_id) from None

    def find_receipt(self, key_hash: str) -> RetryReceipt | None:
        record = self._session.get(TsteIdempotencyRecord, key_hash)
        if record is None:
            return None
        return RetryReceipt(
            key_hash=record.key_hash,
            operation=record.operation,
            body_hash=record.body_hash,
            target_id=record.target_id,
        )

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
