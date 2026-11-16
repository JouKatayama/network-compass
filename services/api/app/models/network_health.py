from app.models.domain import DomainSchema


class NetworkHealthSchema(DomainSchema):
    total_connections: int
    active_count: int
    close_count: int
    dormant_count: int
    weak_tie_count: int
    active_ratio: float
    reconnect_due_count: int
    renewal_count: int
    avg_relationship_strength: float
    avg_reciprocity: float
    avg_channel_diversity: float
