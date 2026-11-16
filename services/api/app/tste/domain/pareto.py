from collections.abc import Callable

from app.tste.domain.scenario import ObjectiveMetrics, ScenarioPurpose


def objective_vector(m: ObjectiveMetrics) -> tuple[float, ...]:
    """All components oriented so that larger is better. Used only for dominance filtering."""
    return (
        m.critical_role_coverage,
        m.verified_skill_coverage,
        -float(m.unconfirmed_items),
        -m.peak_utilization,
        -float(m.multi_role_people),
        -float(m.cross_location_dependencies),
        -m.support_hours_pending,
        float(m.stretch_roles if m.disclosed_stretch_wishes else 0),
    )


def dominates(first: ObjectiveMetrics, second: ObjectiveMetrics) -> bool:
    a, b = objective_vector(first), objective_vector(second)
    return all(x >= y for x, y in zip(a, b, strict=True)) and any(
        x > y for x, y in zip(a, b, strict=True)
    )


def pareto_front[T](items: list[T], metrics_of: Callable[[T], ObjectiveMetrics]) -> list[T]:
    return [
        item
        for item in items
        if not any(
            dominates(metrics_of(other), metrics_of(item)) for other in items if other is not item
        )
    ]


def purpose_preference(purpose: ScenarioPurpose, m: ObjectiveMetrics) -> tuple[float, ...]:
    """Sort key (smaller is preferred) expressing what each purpose emphasises."""
    if purpose is ScenarioPurpose.DELIVERY:
        return (
            -m.verified_skill_coverage,
            float(m.unconfirmed_items),
            float(m.cross_location_dependencies),
            m.support_hours_pending,
            float(m.stretch_roles),
        )
    if purpose is ScenarioPurpose.BALANCED:
        return (
            m.peak_utilization,
            float(m.cross_location_dependencies),
            float(m.multi_role_people),
            -m.verified_skill_coverage,
            float(m.unconfirmed_items),
        )
    if purpose is ScenarioPurpose.GROWTH:
        return (
            -float(m.stretch_roles),
            -m.verified_skill_coverage,
            float(m.unconfirmed_items),
            m.peak_utilization,
        )
    raise ValueError(f"purpose {purpose} is not generated yet")
