"""ADR-017 Slice 1: who sees which project, what the catch-up says, what is recommended and why."""

from datetime import date, timedelta
from typing import Any

import pytest

from app.tci.domain.context import (
    MAX_SHOWN,
    all_recommendations,
    build_brief,
    explain,
    find_context,
    projects_of,
    usable_source,
)
from app.tci.domain.enums import BlockKind, ItemKind, ReasonCode, ReuseRights
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA
from app.tci.domain.models import Source, TciDataset

A = "project-demo-a"
B = "project-demo-b"
DESIGNER, REVIEWER, NEWCOMER, OTHER = (f"member-demo-0{n}" for n in (1, 2, 3, 4))


def ctx(actor: str, project: str = A, data: TciDataset = DATA) -> Any:
    found = find_context(data, actor, project)
    assert found is not None
    return found


def titles(actor: str, project: str = A, data: TciDataset = DATA) -> list[str]:
    return [r.title for r in all_recommendations(data, ctx(actor, project, data))]


def with_asset(asset_id: str, **changes: Any) -> TciDataset:
    assets = tuple(
        a.model_copy(update=changes) if a.asset_id == asset_id else a for a in DATA.assets
    )
    return DATA.model_copy(update={"assets": assets})


def with_source(source_ref: str, **changes: Any) -> TciDataset:
    sources = tuple(
        s.model_copy(update=changes) if s.source_ref == source_ref else s for s in DATA.sources
    )
    return DATA.model_copy(update={"sources": sources})


# ---- who may see a project (AT-TCI-01, 02) ----


def test_a_member_sees_the_projects_they_belong_to_and_no_others() -> None:
    assert [p.project_id for p in projects_of(DATA, DESIGNER).projects] == [A]
    assert [p.project_id for p in projects_of(DATA, OTHER).projects] == [B]
    assert projects_of(DATA, "member-nobody").projects == ()


@pytest.mark.parametrize(
    ("actor", "project"),
    [
        (DESIGNER, B),  # a real project they are not in
        (DESIGNER, "project-does-not-exist"),
        ("member-nobody", A),  # a person the data does not know
        (OTHER, A),
    ],
)
def test_another_project_unknown_project_and_unknown_person_cannot_be_told_apart(
    actor: str, project: str
) -> None:
    assert find_context(DATA, actor, project) is None


def test_every_member_can_see_exactly_their_own_projects() -> None:
    for member in DATA.members:
        for project in DATA.projects:
            mine = any(m.project_id == project.project_id for m in member.memberships)
            assert (find_context(DATA, member.member_id, project.project_id) is not None) is mine


# ---- the catch-up (AT-TCI-01, 10, 11) ----


def test_the_catch_up_has_the_five_blocks_in_order() -> None:
    brief = build_brief(DATA, ctx(DESIGNER))
    assert [b.kind for b in brief.blocks] == list(BlockKind)
    assert brief.project_id == A and brief.data_class == "synthetic" and brief.mode == "shadow"
    assert brief.policy_version == DATA.policy_version and brief.as_of == DATA.as_of


def test_every_statement_names_a_usable_source_with_version_and_date() -> None:
    brief = build_brief(DATA, ctx(DESIGNER))
    shown = [i for b in brief.blocks for i in b.items]
    assert shown
    for item in shown:
        source = usable_source(DATA, item.evidence.source_ref, A)
        assert source is not None
        assert (item.evidence.version, item.evidence.updated_at) == (
            source.version,
            source.updated_at,
        )


def test_a_member_sees_their_own_roles_and_tasks_and_who_reviews_them() -> None:
    mine = next(
        b for b in build_brief(DATA, ctx(DESIGNER)).blocks if b.kind is BlockKind.MY_ASSIGNMENTS
    )
    texts = [i.text for i in mine.items]
    assert any("AI 設計担当" in t for t in texts)
    assert any("設計案の作成" in t and "レビュー担当" in t for t in texts)
    assert not any("顧客要望の整理" in t for t in texts)  # someone else's task


def test_a_decision_whose_source_was_revoked_is_not_shown() -> None:
    decisions = next(
        b for b in build_brief(DATA, ctx(DESIGNER)).blocks if b.kind is BlockKind.DECISIONS
    )
    assert [i.text for i in decisions.items] == ["設計レビューは、毎週水曜に行う。"]
    assert "旧方式" not in repr(build_brief(DATA, ctx(DESIGNER)))


def test_an_expired_must_read_source_is_not_shown() -> None:
    must = next(b for b in build_brief(DATA, ctx(DESIGNER)).blocks if b.kind is BlockKind.MUST_READ)
    assert [i.text for i in must.items] == ["設計方針メモ（架空）"]


def test_a_block_with_nothing_to_show_says_unknown_instead_of_filling_the_gap() -> None:
    brief = build_brief(DATA, ctx(OTHER, B))
    assert (
        BlockKind.DECISIONS in brief.unknown_fields and BlockKind.MUST_READ in brief.unknown_fields
    )
    for block in brief.blocks:
        if block.unknown:
            assert block.items == () and (block.note or "").startswith("情報未確認")
        else:
            assert block.note is None


@pytest.mark.parametrize("source_ref", ["src-a-goal", "src-a-context"])
def test_losing_the_source_of_a_statement_removes_only_that_statement(source_ref: str) -> None:
    data = with_source(source_ref, revoked=True)
    goal = next(
        b
        for b in build_brief(data, ctx(DESIGNER, data=data)).blocks
        if b.kind is BlockKind.GOAL_AND_CONTEXT
    )
    assert len(goal.items) == 1 and not goal.unknown
    assert goal.items[0].evidence.source_ref != source_ref


def test_losing_every_source_of_a_block_makes_it_unknown() -> None:
    data = with_source("src-a-review", valid_until=DATA.as_of - timedelta(days=1))
    brief = build_brief(data, ctx(DESIGNER, data=data))
    assert BlockKind.REVIEW_METHOD in brief.unknown_fields


def test_a_source_of_another_project_supports_nothing_here() -> None:
    assert usable_source(DATA, "src-b-goal", A) is None
    assert usable_source(DATA, "src-b-goal", B) is not None
    assert usable_source(DATA, "src-nope", A) is None


def test_the_catch_up_never_contains_another_projects_text() -> None:
    text = build_brief(DATA, ctx(DESIGNER)).model_dump_json()
    assert "別案件" not in text and "project-demo-b" not in text


# ---- recommendations (AT-TCI-08, 09, 15, 16) ----


def test_the_designer_is_offered_the_template_and_nothing_that_may_not_be_reused() -> None:
    assert titles(DESIGNER) == ["設計レビュー用テンプレート（架空）"]


@pytest.mark.parametrize(
    "hidden",
    [
        "顧客X向け提案書",  # reuse not permitted
        "設計ドラフト Agent",  # reuse needs an approval nobody has given
        "旧設計ガイド",  # expired
        "用途未設定の資料",  # no TCI purpose
        "権利未確認の資料",  # reuse rights unknown
        "出典が取り消された資料",  # its source was revoked
        "別案件の設計メモ",  # another project's
    ],
)
def test_an_asset_that_may_not_be_shown_leaves_no_trace_anywhere(hidden: str) -> None:
    for member in DATA.members:
        for membership in member.memberships:
            context = ctx(member.member_id, membership.project_id)
            recs = all_recommendations(DATA, context)
            blob = " ".join(
                [r.model_dump_json() for r in recs]
                + [build_brief(DATA, context).model_dump_json()]
                + [explain(DATA, r).model_dump_json() for r in recs]
            )
            if member.member_id == OTHER and hidden == "別案件の設計メモ":
                continue  # their own project's memo is rightly theirs
            assert hidden not in blob


def test_how_many_assets_exist_that_the_member_may_not_see_is_never_stated() -> None:
    blob = " ".join(
        r.model_dump_json()
        for m in DATA.members
        for r in all_recommendations(DATA, ctx(m.member_id, m.memberships[0].project_id))
    )
    for word in (
        "hidden",
        "restricted",
        "blocked",
        "withheld",
        "not_permitted",
        "requires_approval",
    ):
        assert word not in blob


def test_something_found_is_never_shown_as_more_approved_than_it_is() -> None:
    for rec in all_recommendations(DATA, ctx(DESIGNER)):
        assert rec.item_kind is ItemKind.KNOWLEDGE
        assert rec.reuse_status == ReuseRights.PERMITTED.value


@pytest.mark.parametrize(
    "rights", [ReuseRights.REQUIRES_APPROVAL, ReuseRights.NOT_PERMITTED, ReuseRights.UNKNOWN]
)
def test_an_asset_stops_being_offered_the_moment_its_rights_stop_being_permitted(
    rights: ReuseRights,
) -> None:
    data = with_asset("asset-design-template", reuse_rights=rights)
    assert titles(DESIGNER, data=data) == []


def test_an_asset_stops_being_offered_when_it_expires_or_loses_its_purpose() -> None:
    expired = with_asset("asset-design-template", valid_until=DATA.as_of - timedelta(days=1))
    assert titles(DESIGNER, data=expired) == []
    assert titles(DESIGNER, data=with_asset("asset-design-template", purposes=())) == []


def test_an_asset_whose_source_is_gone_is_not_offered_and_does_not_come_back() -> None:
    data = with_source("src-asset-template", revoked=True)
    assert titles(DESIGNER, data=data) == []


def test_a_reason_is_given_for_each_recommendation_and_names_the_task() -> None:
    for member in DATA.members:
        for membership in member.memberships:
            for rec in all_recommendations(DATA, ctx(member.member_id, membership.project_id)):
                assert rec.reason_codes and rec.reason_text and rec.evidence
                if rec.item_kind is ItemKind.KNOWLEDGE:
                    assert rec.task_title and rec.task_title in rec.reason_text


def test_a_task_match_and_a_skill_match_are_both_stated() -> None:
    (rec,) = all_recommendations(DATA, ctx(DESIGNER))
    assert rec.reason_codes == (ReasonCode.KNOWLEDGE_REUSE, ReasonCode.TASK_SKILL_RELEVANCE)
    assert rec.task_id == "task-a-1"


def test_a_skill_match_alone_is_stated_as_that_alone() -> None:
    recs = all_recommendations(DATA, ctx(NEWCOMER))
    faq = next(r for r in recs if r.target_ref == "asset-customer-faq")
    assert faq.reason_codes == (ReasonCode.TASK_SKILL_RELEVANCE,)


def test_an_asset_tied_to_nothing_the_member_does_is_not_offered() -> None:
    assert "レビュー観点チェックリスト（架空）" not in titles(DESIGNER)
    assert titles(REVIEWER) == ["レビュー観点チェックリスト（架空）"]


def test_a_new_joiner_is_pointed_at_the_must_read_documents_first() -> None:
    recs = all_recommendations(DATA, ctx(NEWCOMER))
    assert [r.item_kind for r in recs] == [ItemKind.WORK, ItemKind.KNOWLEDGE]
    assert recs[0].reason_codes == (ReasonCode.PROJECT_ONBOARDING,)
    assert recs[0].title == "設計方針メモ（架空）"


def test_someone_who_joined_long_ago_is_not_treated_as_new() -> None:
    assert all(r.item_kind is ItemKind.KNOWLEDGE for r in all_recommendations(DATA, ctx(DESIGNER)))


def test_the_new_joiner_window_ends() -> None:
    later = DATA.model_copy(update={"as_of": date(2026, 12, 20)})
    assert not any(
        r.item_kind is ItemKind.WORK for r in all_recommendations(later, ctx(NEWCOMER, data=later))
    )


def test_the_display_limit_is_honest_about_there_being_more() -> None:
    assert MAX_SHOWN == 5
    many = tuple(
        DATA.assets[0].model_copy(update={"asset_id": f"asset-extra-{i}", "name": f"追加資料{i}"})
        for i in range(8)
    )
    data = DATA.model_copy(update={"assets": DATA.assets + many})
    assert len(all_recommendations(data, ctx(DESIGNER, data=data))) == 9


# ---- determinism and no ranking (AT-TCI-08, 09) ----


def test_the_same_inputs_give_the_same_ids_texts_and_order() -> None:
    first = [r.model_dump_json() for r in all_recommendations(DATA, ctx(NEWCOMER))]
    again = [r.model_dump_json() for r in all_recommendations(DATA, ctx(NEWCOMER))]
    assert first == again


def test_the_order_does_not_depend_on_how_the_catalogue_is_listed() -> None:
    shuffled = DATA.model_copy(update={"assets": tuple(reversed(DATA.assets))})
    assert [r.target_ref for r in all_recommendations(DATA, ctx(NEWCOMER))] == [
        r.target_ref for r in all_recommendations(shuffled, ctx(NEWCOMER, data=shuffled))
    ]


def test_a_recommendation_id_is_for_one_person_one_target_and_one_policy_version() -> None:
    ids = {
        (m.member_id, r.target_ref): r.recommendation_id
        for m in DATA.members
        for ms in m.memberships
        for r in all_recommendations(DATA, ctx(m.member_id, ms.project_id))
    }
    assert len(set(ids.values())) == len(ids)
    other_policy = DATA.model_copy(update={"policy_version": "tci-policy-2"})
    (rec,) = all_recommendations(DATA, ctx(DESIGNER))
    (changed,) = all_recommendations(other_policy, ctx(DESIGNER, data=other_policy))
    assert rec.recommendation_id != changed.recommendation_id


def test_two_members_of_one_role_get_no_score_or_order_between_them() -> None:
    both = DATA.model_copy(
        update={
            "members": tuple(
                m.model_copy(update={"member_id": f"{m.member_id}-twin"})
                if m.member_id == DESIGNER
                else m
                for m in DATA.members
            )
            + tuple(m for m in DATA.members if m.member_id == DESIGNER)
        }
    )
    twin = [r.target_ref for r in all_recommendations(both, ctx(f"{DESIGNER}-twin", data=both))]
    original = [r.target_ref for r in all_recommendations(both, ctx(DESIGNER, data=both))]
    assert twin == original


# ---- explanation (AT-TCI-10) ----


def test_an_explanation_says_what_why_to_whom_when_and_on_which_source() -> None:
    (rec,) = all_recommendations(DATA, ctx(DESIGNER))
    why = explain(DATA, rec).why
    assert [w.split(":")[0] for w in why] == ["何が", "なぜ", "誰に", "いつ", "どの情報に基づいて"]
    assert "設計レビュー用テンプレート" in why[0] and rec.reason_text in why[1]
    assert DATA.as_of.isoformat() in why[3]
    assert rec.evidence[0].title in why[4] and f"版 {rec.evidence[0].version}" in why[4]


def test_an_explanation_never_mentions_anyone_else_or_a_comparison() -> None:
    for member in DATA.members:
        for ms in member.memberships:
            for rec in all_recommendations(DATA, ctx(member.member_id, ms.project_id)):
                text = explain(DATA, rec).model_dump_json()
                assert "member-demo" not in text
                for word in ("より", "比べ", "人気", "相性", "順位"):
                    assert word not in text


def test_a_source_is_either_usable_or_not_there_at_all() -> None:
    expired = Source(
        source_ref="s",
        project_id=A,
        title="x",
        version="1",
        updated_at=DATA.as_of,
        valid_until=DATA.as_of - timedelta(days=1),
    )
    assert not expired.is_usable(DATA.as_of)
    assert expired.model_copy(update={"valid_until": DATA.as_of}).is_usable(DATA.as_of)
    assert not expired.model_copy(update={"valid_until": None, "revoked": True}).is_usable(
        DATA.as_of
    )


# ---- found by breaking the rules one by one ----


def test_an_asset_filed_under_another_project_is_not_offered_even_with_a_source_that_fits() -> None:
    stray = with_asset("asset-b-memo", task_ids=("task-a-1",), source_ref="src-asset-template")
    assert titles(DESIGNER, data=stray) == ["設計レビュー用テンプレート（架空）"]


def test_two_people_offered_the_same_thing_get_different_recommendation_ids() -> None:
    twin = DATA.members[2].model_copy(update={"member_id": "member-demo-03-twin"})
    both = DATA.model_copy(update={"members": DATA.members + (twin,)})
    first = {
        r.target_ref: r.recommendation_id
        for r in all_recommendations(both, ctx(NEWCOMER, data=both))
    }
    second = {
        r.target_ref: r.recommendation_id
        for r in all_recommendations(both, ctx("member-demo-03-twin", data=both))
    }
    assert first.keys() == second.keys()
    assert all(first[t] != second[t] for t in first)


def test_a_recommendation_expires_with_whichever_ends_first_the_asset_or_its_source() -> None:
    sooner = with_source("src-asset-template", valid_until=date(2027, 1, 31))
    (rec,) = all_recommendations(sooner, ctx(DESIGNER, data=sooner))
    assert rec.expires_at == date(2027, 1, 31)
    (plain,) = all_recommendations(DATA, ctx(DESIGNER))
    assert plain.expires_at == date(2027, 3, 31)
    open_ended = with_asset("asset-design-template", valid_until=None)
    (rec3,) = all_recommendations(open_ended, ctx(DESIGNER, data=open_ended))
    assert rec3.expires_at is None
