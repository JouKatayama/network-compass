"""Deterministic PoV-scale fictitious dataset: 15 people, 3 projects, 12 roles, 3 experts."""

from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import EvidenceLevel, Purpose, SupportType, WorkMode
from app.tste.domain.models import (
    CapabilityEvidence,
    CapacityWindow,
    Period,
    Project,
    RoleRequirement,
    SharedPreference,
    SkillRequirement,
    SupportOffer,
    TstePerson,
    WorkContext,
)
from app.tste.fixtures.demo import PERIOD

SKILLS = (
    "ROL-CUSTCOORD",
    "TEC-AIDESIGN",
    "FNC-REQDEF",
    "ROL-QA",
    "BEH-KNOWLEDGE",
    "TEC-DATAENG",
    "IND-WELFARE",
    "FNC-CHANGEMGMT",
)
LOCATIONS = ("大阪", "名古屋", "東京", "福岡")
LEVEL_CYCLE = (
    EvidenceLevel.L2,
    EvidenceLevel.L3,
    EvidenceLevel.L4,
    EvidenceLevel.L1,
    EvidenceLevel.L5,
)
PROJECT_PERIODS = (
    PERIOD,
    Period(start=date(2026, 12, 1), end=date(2027, 3, 31)),
    Period(start=date(2027, 1, 15), end=date(2027, 4, 30)),
)


def build_extended_demo() -> TsteDataset:
    projects = tuple(
        Project(
            project_id=f"pov-ext-{n}",
            name=f"架空案件{n}",
            outcome=f"架空の成果{n}を期限内に顧客へ提示する",
            period=PROJECT_PERIODS[n - 1],
            work_locations=LOCATIONS[:3],
        )
        for n in (1, 2, 3)
    )
    roles = tuple(
        RoleRequirement(
            role_id=f"role-ext-{n}-{k}",
            project_id=f"pov-ext-{n}",
            title=f"架空Role {n}-{k}",
            objective=f"案件{n}のRole {k}の責任範囲を担う",
            period=PROJECT_PERIODS[n - 1],
            required_skills=(
                SkillRequirement(
                    skill_id=SKILLS[(n * 3 + k) % len(SKILLS)],
                    min_evidence_level=EvidenceLevel.L2 if k % 2 else EvidenceLevel.L3,
                ),
            ),
            capacity_hours_per_week=6 + 4 * k,
        )
        for n in (1, 2, 3)
        for k in (1, 2, 3, 4)
    )
    persons: list[TstePerson] = []
    evidence: list[CapabilityEvidence] = []
    capacity: list[CapacityWindow] = []
    preferences: list[SharedPreference] = []
    for i in range(15):
        person_id = f"p-ext-{i:02d}"
        persons.append(
            TstePerson(
                person_id=person_id,
                pseudonym=f"メンバー{i:02d}（架空）",
                current_role="シニア" if i % 5 == 0 else "コンサルタント",
                can_serve_as_approver=i % 5 == 0,
            )
        )
        for j in range(3):
            skill_id = SKILLS[(i + j) % len(SKILLS)]
            level = LEVEL_CYCLE[(i + j) % len(LEVEL_CYCLE)]
            unregistered = (i + j) % 7 == 0
            evidence.append(
                CapabilityEvidence(
                    evidence_id=f"ev-ext-{i:02d}-{j}",
                    person_id=person_id,
                    skill_id=skill_id,
                    level=EvidenceLevel.UNKNOWN if unregistered else level,
                    provenance=None if unregistered else "架空のレビュー済み成果物",
                    verified_by=None if unregistered else "reviewer-demo",
                    verified_at=None if unregistered else date(2026, 6, 30),
                    valid_until=None if unregistered else date(2027, 12, 31),
                )
            )
        capacity.append(
            CapacityWindow(
                capacity_id=f"cap-ext-{i:02d}",
                person_id=person_id,
                period=Period(start=date(2026, 11, 16), end=date(2027, 4, 30)),
                available_hours_per_week=10 + (i % 4) * 10,
                work_context=WorkContext(
                    location=LOCATIONS[i % len(LOCATIONS)],
                    work_mode=(WorkMode.HYBRID, WorkMode.REMOTE, WorkMode.ONSITE)[i % 3],
                ),
            )
        )
        if i % 3 == 0:
            preferences.append(
                SharedPreference(
                    preference_id=f"pref-ext-{i:02d}",
                    person_id=person_id,
                    disclosure_scope=(Purpose.SCENARIO_COMPARISON,) if i % 2 == 0 else (),
                    stretch_skill_ids=(SKILLS[(i + 1) % len(SKILLS)],),
                )
            )
    offers = tuple(
        SupportOffer(
            offer_id=f"offer-ext-{n}",
            expert_person_id=f"p-ext-{n * 5:02d}",
            skill_ids=(SKILLS[n], SKILLS[n + 1]),
            support_type=(SupportType.REVIEW, SupportType.MENTOR, SupportType.KNOWLEDGE_TRANSFER)[
                n
            ],
            max_hours_per_week=2 + n,
        )
        for n in (0, 1, 2)
    )
    return TsteDataset(
        projects=projects,
        roles=roles,
        persons=tuple(persons),
        evidence=tuple(evidence),
        capacity=tuple(capacity),
        preferences=tuple(preferences),
        support_offers=offers,
    )
