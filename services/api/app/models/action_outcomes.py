from app.models.domain import DomainSchema


class ActionOutcomesSchema(DomainSchema):
    contacted_count: int
    deepened_count: int
    window_days: int
    deepened_ratio: float
