"""Insights for the person themself: derived from their own records, kind in tone, never a score."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.domain.entities import PersonSkill
from app.domain.insights import (
    MAX_INSIGHTS,
    NOTICE,
    ActionKind,
    Insight,
    InsightKind,
    build_insights,
)
from app.domain.network_gap_engine import NetworkGapItem, NetworkGapReport

NOW = datetime(2026, 11, 28, tzinfo=UTC)
ME = uuid4()
FORBIDDEN = (
    "孤立",
    "離職",
    "リスク",
    "スコア",
    "順位",
    "ランキング",
    "相性",
    "不足",
    "足りない",
    "問題",
    "遅れ",
    "危険",
    "注意",
)


def org_gap(name: str, org_id: UUID | None = None, *, severity: str = "MEDIUM") -> NetworkGapItem:
    return NetworkGapItem(
        gap_type="ORG_DIVERSITY",
        label=f"{name}とのつながりがない",
        severity=severity,  # type: ignore[arg-type]
        organization_id=org_id if org_id is not None else uuid4(),
        organization_name=name,
    )


def location_gap() -> NetworkGapItem:
    return NetworkGapItem(
        gap_type="LOCATION_DIVERSITY", label="海外・他拠点との接点が少ない", severity="MEDIUM"
    )


def skill(*, public: bool) -> PersonSkill:
    return PersonSkill(person_id=ME, skill_id=uuid4(), declared_at=NOW, is_public=public)


def report(*gaps: NetworkGapItem) -> NetworkGapReport:
    return NetworkGapReport(gaps=tuple(gaps))


def texts(items: tuple[Insight, ...]) -> str:
    return " ".join(f"{i.headline} {i.basis} {i.action.label}" for i in items) + NOTICE


# ---- organisation bridges ----


def test_an_organisation_the_person_has_no_tie_with_becomes_a_way_to_widen_the_circle() -> None:
    org = uuid4()
    [item] = build_insights(report(org_gap("Strategy & Consulting", org)), ())
    assert item.kind is InsightKind.ORG_BRIDGE
    assert item.insight_id == f"org_bridge:{org}"
    assert "Strategy & Consulting" in item.headline
    assert item.action.kind is ActionKind.PEOPLE_SEARCH
    assert item.action.organization_id == org
    assert "Strategy & Consulting" in item.action.label


def test_the_reason_is_given_and_says_that_having_no_tie_is_not_an_assessment() -> None:
    [item] = build_insights(report(org_gap("Industry X")), ())
    assert "あなたが記録したつながり" in item.basis
    assert "評価とは関係ありません" in item.basis


def test_a_location_gap_alone_makes_no_insight() -> None:
    assert build_insights(report(location_gap()), ()) == ()


def test_a_gap_without_an_organisation_to_point_at_is_skipped() -> None:
    nameless = NetworkGapItem(
        gap_type="ORG_DIVERSITY",
        label="とのつながりがない",
        severity="LOW",
        organization_id=uuid4(),
    )
    idless = NetworkGapItem(
        gap_type="ORG_DIVERSITY", label="X", severity="LOW", organization_name="X"
    )
    assert build_insights(report(nameless, idless), ()) == ()


def test_the_severity_of_a_gap_never_reaches_the_insight() -> None:
    mild = build_insights(report(org_gap("X", UUID(int=1), severity="LOW")), ())
    strong = build_insights(report(org_gap("X", UUID(int=1), severity="HIGH")), ())
    assert mild == strong


# ---- skill visibility ----


def test_private_skills_get_an_invitation_that_is_free_to_decline() -> None:
    [item] = build_insights(report(), (skill(public=False), skill(public=False)))
    assert item.kind is InsightKind.SKILL_VISIBILITY
    assert item.insight_id == "skill_visibility"
    assert item.action.kind is ActionKind.SETTINGS_SKILLS
    assert item.action.organization_id is None
    assert "公開しなくても不利益はなく" in item.basis
    assert "いつでも非公開に戻せます" in item.basis


@pytest.mark.parametrize(
    "skills",
    [(), (skill(public=True),), (skill(public=False), skill(public=True))],
    ids=["none declared", "all public", "some public"],
)
def test_no_invitation_when_there_is_nothing_private_to_open_or_something_is_open(
    skills: tuple[PersonSkill, ...],
) -> None:
    assert build_insights(report(), skills) == ()


# ---- how they are put together ----


def test_organisation_bridges_come_first_in_the_gap_order_then_skill_visibility() -> None:
    a, b = uuid4(), uuid4()
    items = build_insights(
        report(org_gap("A", a), location_gap(), org_gap("B", b)), (skill(public=False),)
    )
    assert [i.insight_id for i in items] == [
        f"org_bridge:{a}",
        f"org_bridge:{b}",
        "skill_visibility",
    ]


def test_no_more_than_three_are_shown() -> None:
    many = report(*(org_gap(f"Org{i}") for i in range(6)))
    assert len(build_insights(many, (skill(public=False),))) == MAX_INSIGHTS == 3


def test_the_same_records_give_the_same_insights() -> None:
    gaps = report(org_gap("A", UUID(int=7)), org_gap("B", UUID(int=8)))
    own = (skill(public=False),)
    assert build_insights(gaps, own) == build_insights(gaps, own)


def test_each_insight_has_its_own_id() -> None:
    items = build_insights(report(org_gap("A"), org_gap("B")), (skill(public=False),))
    ids = [i.insight_id for i in items]
    assert len(ids) == len(set(ids))


def test_no_insight_names_a_person() -> None:
    items = build_insights(report(org_gap("A")), (skill(public=False),))
    for item in items:
        assert not {f.name for f in item.__dataclass_fields__.values()} & {"person", "person_id"}


# ---- the words ----


def test_no_word_of_judgement_prediction_or_ranking_is_used() -> None:
    items = build_insights(
        report(org_gap("Technology / AI & Data", severity="HIGH"), org_gap("B")),
        (skill(public=False),),
    )
    text = texts(items)
    assert [w for w in FORBIDDEN if w in text] == []


def test_the_notice_says_who_sees_it_and_that_nothing_is_recorded() -> None:
    assert "あなた以外には表示されず" in NOTICE
    assert "評価や配置には使われません" in NOTICE
    assert "見たことも、記録しません" in NOTICE
