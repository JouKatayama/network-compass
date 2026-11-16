from typing import Literal

from app.models.domain import DomainSchema


class NetworkGapItemSchema(DomainSchema):
    gap_type: Literal["ORG_DIVERSITY", "LOCATION_DIVERSITY"]
    label: str
    severity: Literal["LOW", "MEDIUM", "HIGH"]


class NetworkGapResponseSchema(DomainSchema):
    gaps: list[NetworkGapItemSchema]
