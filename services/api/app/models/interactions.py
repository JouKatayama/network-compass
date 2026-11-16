from typing import Annotated, Literal
from uuid import UUID

InteractionContextTag = Literal["social", "business", "project"]

from pydantic import AwareDatetime, Field, model_validator

from app.domain.enums import DurationBucket, InteractionType
from app.models.domain import DomainSchema

AnalogCaptureType = Literal[
    InteractionType.OFFICE_CHAT,
    InteractionType.COFFEE,
    InteractionType.LUNCH,
    InteractionType.DINNER,
    InteractionType.COMMUNITY,
    InteractionType.ACTIVITY,
    InteractionType.OTHER,
    InteractionType.MENTORING_SESSION,
]


class InteractionCaptureRequestSchema(DomainSchema):
    client_request_id: UUID
    # deprecated: use other_person_ids instead
    other_person_id: UUID | None = None
    other_person_ids: Annotated[list[UUID], Field(min_length=1, max_length=5)] | None = None
    type: AnalogCaptureType
    duration_bucket: DurationBucket
    occurred_at: AwareDatetime

    context_tag: InteractionContextTag | None = None
    business_context_ref: str | None = None

    @model_validator(mode="after")
    def resolve_other_person_ids(self) -> "InteractionCaptureRequestSchema":
        if self.other_person_ids is None and self.other_person_id is None:
            raise ValueError("either other_person_id or other_person_ids must be provided")
        if self.other_person_ids is None:
            object.__setattr__(self, "other_person_ids", [self.other_person_id])
        elif len(set(self.other_person_ids)) != len(self.other_person_ids):
            raise ValueError("other_person_ids must not contain duplicates")
        return self


class InteractionCaptureResultSchema(DomainSchema):
    interaction_id: UUID
    other_person_ids: list[UUID]
    occurred_at: AwareDatetime
    type: AnalogCaptureType
    duration_bucket: DurationBucket
    replayed: bool
