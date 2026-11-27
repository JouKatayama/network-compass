"""HC-T1 / HC-T2 / HC-T3: the TSTE schema must not contain forbidden fields."""

import enum
import inspect
import re
import types
import typing

from pydantic import BaseModel

from app.tste.domain import (
    capability_diff,
    capability_graph,
    capability_plan,
    dataset,
    decision,
    evaluation,
    governance,
    kpi,
    models,
    proposal,
    reason_codes,
    scenario,
)

FORBIDDEN_TOKENS = {
    # protected attributes / sensitive data (HC-T3)
    "age", "birth", "birthday", "gender", "sex", "nationality", "ethnicity", "race",
    "religion", "marital", "family", "health", "disability", "pregnancy",
    # personality / emotion / diligence inference (HC-T3)
    "personality", "emotion", "sentiment", "mood", "diligence", "attitude", "temperament",
    # person-level scoring / ranking (HC-T1)
    "rank", "ranking", "rating", "stars", "overall", "aptitude", "potential",
    "probability", "likelihood",
    # relationship / network metrics (HC-T2)
    "relationship", "strength", "interaction", "closeness", "popularity", "centrality",
    "influence",
    # Network-derived names named in the Capability Graph proposal (ADR-015)
    "contact", "hop", "introducer", "memory",
}  # fmt: skip


def model_classes() -> list[type[BaseModel]]:
    found: list[type[BaseModel]] = []
    for module in (
        models,
        dataset,
        proposal,
        evaluation,
        reason_codes,
        scenario,
        decision,
        governance,
        kpi,
        capability_graph,
        capability_diff,
        capability_plan,
    ):
        for _, member in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(member, BaseModel)
                and member.__module__ == module.__name__
                and member is not BaseModel
            ):
                found.append(member)
    return found


def tokens(field_name: str) -> set[str]:
    return set(re.split(r"[_\W]+", field_name.lower())) - {""}


def test_schema_has_model_classes() -> None:
    names = {cls.__name__ for cls in model_classes()}
    assert {"RoleRequirement", "CapabilityEvidence", "SupportOffer", "TsteDataset"} <= names


def test_no_forbidden_field_names() -> None:
    offenders = [
        f"{cls.__name__}.{field}"
        for cls in model_classes()
        for field in cls.model_fields
        if tokens(field) & FORBIDDEN_TOKENS
    ]
    assert offenders == []


def test_no_forbidden_enum_values() -> None:
    from app.tste.domain import enums

    offenders = [
        f"{cls.__name__}.{member.name}"
        for _, cls in inspect.getmembers(enums, inspect.isclass)
        if cls.__module__ == enums.__name__ and issubclass(cls, enum.Enum)
        for member in cls
        if tokens(str(member.value)) & FORBIDDEN_TOKENS
    ]
    assert offenders == []


def test_collaboration_needs_are_a_closed_self_declared_list() -> None:
    from app.tste.domain.enums import CollaborationNeed

    assert {m.value for m in CollaborationNeed} == {
        "sync_meeting_needed",
        "written_spec_preferred",
        "frequent_review_preferred",
        "onsite_preferred",
    }


def test_all_nested_models_are_covered() -> None:
    """Guard: every BaseModel referenced from TsteDataset fields is in model_classes()."""
    covered = set(model_classes())

    def referenced(annotation: object) -> set[type[BaseModel]]:
        out: set[type[BaseModel]] = set()
        if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
            out.add(annotation)
        for arg in typing.get_args(annotation):
            if isinstance(arg, (type, types.GenericAlias, types.UnionType)) or typing.get_args(arg):
                out |= referenced(arg)
        return out

    reachable: set[type[BaseModel]] = set()
    stack: list[type[BaseModel]] = [dataset.TsteDataset]
    while stack:
        cls = stack.pop()
        if cls in reachable:
            continue
        reachable.add(cls)
        for info in cls.model_fields.values():
            stack.extend(referenced(info.annotation))
    assert reachable <= covered
