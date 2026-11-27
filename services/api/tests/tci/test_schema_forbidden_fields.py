"""The TCI schema carries no protected attribute, personal score, ranking or relationship field."""

import enum
import inspect
import re
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.tci.domain import enums, governance, models, views

FORBIDDEN_TOKENS = {
    # protected attributes / sensitive data
    "age", "birth", "birthday", "gender", "sex", "nationality", "ethnicity", "race",
    "religion", "marital", "family", "health", "disability", "pregnancy",
    "consultation", "counseling", "chat", "email", "message", "calendar",
    # personality / emotion / diligence inference
    "personality", "emotion", "sentiment", "mood", "diligence", "attitude", "temperament",
    # person-level scoring, ranking, popularity
    "rank", "ranking", "rating", "stars", "overall", "aptitude", "potential",
    "probability", "likelihood", "score", "popularity", "popular", "best", "match",
    # relationship / network metrics
    "relationship", "strength", "interaction", "closeness", "centrality",
    "influence", "contact", "hop", "introducer", "memory",
    # what the person did on the screen: never kept as a signal about them
    "click", "clicks", "clicked", "viewed", "opened", "seen", "unread",
}  # fmt: skip


def tokens(name: str) -> set[str]:
    return set(re.split(r"[_\W]+", name.lower())) - {""}


def model_classes() -> list[type[BaseModel]]:
    found: list[type[BaseModel]] = []
    for module in (models, views, governance):
        for _, member in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(member, BaseModel)
                and member.__module__ == module.__name__
                and member is not BaseModel
            ):
                found.append(member)
    return found


def test_schema_has_model_classes() -> None:
    names = {c.__name__ for c in model_classes()}
    assert {"Source", "Asset", "Recommendation", "BriefView", "TciAuditEvent"} <= names


def test_no_forbidden_field_names() -> None:
    offenders = [
        f"{cls.__name__}.{field}"
        for cls in model_classes()
        for field in cls.model_fields
        if tokens(field) & FORBIDDEN_TOKENS
    ]
    assert offenders == []


def test_no_forbidden_enum_values() -> None:
    offenders = []
    for module in (enums, governance):
        for _, member in inspect.getmembers(module, inspect.isclass):
            if issubclass(member, enum.Enum) and member.__module__ == module.__name__:
                offenders += [
                    f"{member.__name__}.{m.name}"
                    for m in member
                    if tokens(str(m.value)) & FORBIDDEN_TOKENS
                ]
    assert offenders == []


def test_a_model_refuses_a_field_it_does_not_know() -> None:
    extra: dict[str, Any] = {"relationship_strength": 3}
    with pytest.raises(ValidationError):
        models.Source(
            source_ref="s",
            project_id="p",
            title="t",
            version="1",
            updated_at="2026-11-17",
            **extra,
        )
    with pytest.raises(ValidationError):
        views.ProjectLabel(project_id="p", name="n", **{"two_hop": []})


def test_a_member_has_no_owner_field_on_an_asset() -> None:
    assert not [f for f in models.Asset.model_fields if tokens(f) & {"owner", "owners"}]
    assert not [f for f in views.Recommendation.model_fields if tokens(f) & {"owner", "owners"}]


def test_tci_never_shows_whether_a_tste_scenario_could_be_carried_out() -> None:
    words = {"feasible", "feasibility", "executable", "scenario", "assignment", "approved"}
    offenders = [
        f"{cls.__name__}.{field}"
        for cls in model_classes()
        for field in cls.model_fields
        if tokens(field) & words
    ]
    assert offenders == []
