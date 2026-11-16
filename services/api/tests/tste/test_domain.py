from datetime import date

import pytest
from pydantic import ValidationError

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import EvidenceLevel, Purpose
from app.tste.domain.io import (
    dataset_from_json,
    dataset_to_json,
    evidence_from_csv,
    evidence_to_csv,
    roles_from_csv,
    roles_to_csv,
)
from app.tste.domain.models import (
    CapabilityEvidence,
    Period,
    SharedPreference,
    SkillRequirement,
    SupportOffer,
)
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from app.tste.fixtures.extended import build_extended_demo


def test_unknown_evidence_is_distinct_from_any_level() -> None:
    assert EvidenceLevel.UNKNOWN.ordinal is None
    assert EvidenceLevel.L3.ordinal == 3
    dataset = build_five_person_demo()
    unknown = [e for e in dataset.evidence if e.level is EvidenceLevel.UNKNOWN]
    assert unknown, "demo must contain unknown evidence (AT-04)"
    assert all(not e.is_verified(AS_OF) for e in unknown)


def test_unknown_evidence_needs_no_provenance_but_verified_levels_do() -> None:
    CapabilityEvidence(
        evidence_id="e1", person_id="p", skill_id="TEC-X", level=EvidenceLevel.UNKNOWN
    )
    with pytest.raises(ValidationError, match="requires provenance"):
        CapabilityEvidence(
            evidence_id="e1", person_id="p", skill_id="TEC-X", level=EvidenceLevel.L3
        )


def test_expired_evidence_is_not_verified_but_keeps_its_level() -> None:
    expired = next(e for e in build_five_person_demo().evidence if e.evidence_id == "ev-b-ai")
    assert expired.level is EvidenceLevel.L3
    assert expired.is_expired(AS_OF)
    assert not expired.is_verified(AS_OF)


def test_requirement_cannot_demand_unknown_level() -> None:
    with pytest.raises(ValidationError):
        SkillRequirement(skill_id="TEC-X", min_evidence_level=EvidenceLevel.UNKNOWN)


def test_skill_id_must_use_five_axis_prefix() -> None:
    with pytest.raises(ValidationError):
        SkillRequirement(skill_id="XYZ-1", min_evidence_level=EvidenceLevel.L2)


def test_period_rejects_reversed_dates() -> None:
    with pytest.raises(ValidationError):
        Period(start=date(2027, 1, 2), end=date(2027, 1, 1))


def test_preference_not_disclosed_is_not_usable() -> None:
    dataset = build_five_person_demo()
    undisclosed = next(p for p in dataset.preferences if p.person_id == "p-d")
    disclosed = next(p for p in dataset.preferences if p.person_id == "p-c")
    assert not undisclosed.is_usable_for(Purpose.SCENARIO_COMPARISON, AS_OF)
    assert disclosed.is_usable_for(Purpose.SCENARIO_COMPARISON, AS_OF)
    assert not disclosed.is_usable_for(Purpose.GROWTH_SUPPORT, AS_OF)


def test_revoked_or_expired_preference_is_not_usable() -> None:
    scope = (Purpose.SCENARIO_COMPARISON,)
    revoked = SharedPreference(
        preference_id="x", person_id="p", disclosure_scope=scope, revoked=True
    )
    expired = SharedPreference(
        preference_id="y", person_id="p", disclosure_scope=scope, expires_at=date(2026, 1, 1)
    )
    assert not revoked.is_usable_for(Purpose.SCENARIO_COMPARISON, AS_OF)
    assert not expired.is_usable_for(Purpose.SCENARIO_COMPARISON, AS_OF)


def test_support_offer_usable_only_when_declared_and_current() -> None:
    offer = build_five_person_demo().support_offers[0]
    assert offer.is_usable(AS_OF)
    assert not SupportOffer(**{**offer.model_dump(), "revoked": True}).is_usable(AS_OF)
    assert not SupportOffer(**{**offer.model_dump(), "disclosure_scope": ()}).is_usable(AS_OF)


def test_dataset_rejects_dangling_references() -> None:
    dataset = build_five_person_demo()
    bad = dataset.evidence[0].model_copy(update={"person_id": "ghost"})
    with pytest.raises(ValidationError, match="unknown person_id"):
        TsteDataset(**{**dataset.__dict__, "evidence": (bad, *dataset.evidence[1:])})


def test_dataset_rejects_duplicate_ids() -> None:
    dataset = build_five_person_demo()
    with pytest.raises(ValidationError, match="duplicate person_id"):
        TsteDataset(**{**dataset.__dict__, "persons": (dataset.persons[0], *dataset.persons)})


def test_five_person_demo_shape() -> None:
    dataset = build_five_person_demo()
    assert len(dataset.persons) == 5
    assert len(dataset.roles) == 5
    locations = sorted(c.work_context.location for c in dataset.capacity)
    assert locations == ["名古屋", "大阪", "大阪", "大阪", "東京"]


def test_extended_demo_is_pov_scale_and_deterministic() -> None:
    first, second = build_extended_demo(), build_extended_demo()
    assert first == second
    assert len(first.persons) == 15
    assert len(first.projects) == 3
    assert 10 <= len(first.roles) <= 20


@pytest.mark.parametrize("builder", [build_five_person_demo, build_extended_demo])
def test_json_round_trip_is_lossless(builder) -> None:  # type: ignore[no-untyped-def]
    dataset = builder()
    assert dataset_from_json(dataset_to_json(dataset)) == dataset


@pytest.mark.parametrize("builder", [build_five_person_demo, build_extended_demo])
def test_roles_csv_round_trip_is_lossless(builder) -> None:  # type: ignore[no-untyped-def]
    roles = builder().roles
    assert roles_from_csv(roles_to_csv(roles)) == roles


@pytest.mark.parametrize("builder", [build_five_person_demo, build_extended_demo])
def test_evidence_csv_round_trip_is_lossless(builder) -> None:  # type: ignore[no-untyped-def]
    evidence = builder().evidence
    assert evidence_from_csv(evidence_to_csv(evidence)) == evidence


def test_models_are_frozen_and_reject_unknown_fields() -> None:
    project = build_five_person_demo().projects[0]
    with pytest.raises(ValidationError):
        project.name = "changed"
    with pytest.raises(ValidationError):
        type(project)(**{**project.model_dump(), "age": 30})
