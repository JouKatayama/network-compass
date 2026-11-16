from datetime import datetime
from uuid import UUID

from app.models.domain import DomainSchema
from app.models.people import PersonIdentitySchema


class ProfileViewerSchema(DomainSchema):
    viewer: PersonIdentitySchema
    viewed_at: datetime


class ProfileViewsResponseSchema(DomainSchema):
    viewers: list[ProfileViewerSchema]
    window_days: int = 30
