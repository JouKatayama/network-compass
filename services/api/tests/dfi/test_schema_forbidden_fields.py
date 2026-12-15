"""The DFI schema must carry no protected attribute, personal score or relationship field."""

import enum
import inspect
import re

import pytest
from pydantic import BaseModel, ValidationError

from app.dfi.application import policy_views
from app.dfi.domain import analytics, enums, flow, policy, policy_copy, request, work
from tests.dfi.support import draft

FORBIDDEN_TOKENS = {
    # protected attributes / sensitive data
    "age", "birth", "birthday", "gender", "sex", "nationality", "ethnicity", "race",
    "religion", "marital", "family", "health", "disability", "pregnancy",
    "consultation", "counseling", "chat", "email", "message", "calendar",
    # personality / emotion / diligence inference
    "personality", "emotion", "sentiment", "mood", "diligence", "attitude", "temperament",
    # person-level scoring, ranking, speed
    "rank", "ranking", "rating", "stars", "overall", "aptitude", "potential",
    "probability", "likelihood", "score", "speed", "responsiveness", "latency",
    # relationship / network metrics
    "relationship", "strength", "interaction", "closeness", "popularity", "centrality",
    "influence", "contact", "hop", "introducer", "memory",
    # an approval the tool would make itself
    "approved", "approval", "approve",
}  # fmt: skip


def tokens(name: str) -> set[str]:
    return set(re.split(r"[_\W]+", name.lower())) - {""}


def model_classes() -> list[type[BaseModel]]:
    found: list[type[BaseModel]] = []
    for module in (policy, policy_copy, request, flow, analytics, policy_views, work):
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
    assert {"JudgmentRequest", "PolicyRule", "Classification", "JudgmentEvent"} <= names


def test_no_forbidden_field_names() -> None:
    offenders = [
        f"{cls.__name__}.{field}"
        for cls in model_classes()
        for field in cls.model_fields
        if tokens(field) & FORBIDDEN_TOKENS
    ]
    assert offenders == []


def test_no_forbidden_enum_values() -> None:
    offenders = [
        f"{cls.__name__}.{member.name}"
        for _, cls in inspect.getmembers(enums, inspect.isclass)
        if cls.__module__ == enums.__name__ and issubclass(cls, enum.Enum)
        for member in cls
        if tokens(str(member.value)) & FORBIDDEN_TOKENS
    ]
    assert offenders == []


@pytest.mark.parametrize(
    "extra",
    [
        "age",
        "gender",
        "nationality",
        "health_note",
        "consultation_record",
        "chat_log",
        "relationship_strength",
        "two_hop_path",
        "contact_history",
        "second_brain",
        "responsiveness_score",
    ],
)
def test_such_a_field_is_refused_when_it_is_sent_in(extra: str) -> None:
    with pytest.raises(ValidationError):
        request.JudgmentRequest.model_validate({**draft().model_dump(), extra: "x"})


def test_an_event_cannot_carry_a_score_for_a_person() -> None:
    assert not [f for f in flow.JudgmentEvent.model_fields if tokens(f) & FORBIDDEN_TOKENS]
