"""DR-23: TCI and TSTE share no data at run time. Where the demos meet, the identifiers line up.

This test lives outside both packages on purpose: it is the one place that may look at both.
"""

from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as TCI
from app.tste.fixtures.demo import build_five_person_demo

TSTE = build_five_person_demo()

TSTE_SKILLS = {r.skill_id for role in TSTE.roles for r in role.required_skills}
TCI_SKILLS = {s for task in TCI.tasks for s in task.skill_ids} | {
    s for asset in TCI.assets for s in asset.skill_ids
}


def test_a_skill_both_demos_know_is_spelled_the_same_way() -> None:
    shared = TCI_SKILLS & TSTE_SKILLS
    assert {"TEC-AIDESIGN", "ROL-CUSTCOORD"} <= shared


def test_a_skill_only_tci_knows_looks_like_a_skill_id_and_is_not_a_tste_one() -> None:
    only_tci = TCI_SKILLS - TSTE_SKILLS
    assert only_tci == {"TEC-REVIEW"}
    assert all(skill.count("-") == 1 and skill.isupper() for skill in only_tci)


def test_tci_member_ids_are_not_tste_person_ids() -> None:
    tste_people = {p.person_id for p in TSTE.persons}
    assert not {m.member_id for m in TCI.members} & tste_people


def test_tci_has_its_own_asset_ids_and_no_tste_asset_is_read() -> None:
    tste_assets = {a.asset_id for a in TSTE.assets}
    assert not {a.asset_id for a in TCI.assets} & tste_assets
