"""FR-NET-10.2, 10.3: Scout lists people in a fixed, neutral order and never the searcher."""

from collections import Counter

from app.infrastructure.persistence import SqlAlchemyFactRepository
from tests.api.test_home_feed import HomeFeedApiFixture, _person
from tests.api.test_home_feed import home_feed_api as home_feed_api  # noqa: F401

ME = {"X-Network-Compass-Persona": "P001"}


def _search(fixture: HomeFeedApiFixture, skill_id: object) -> list[dict[str, object]]:
    response = fixture.client.get(f"/api/v1/scout/search?skillId={skill_id}", headers=ME)
    assert response.status_code == 200, response.text
    items: list[dict[str, object]] = response.json()["items"]
    return items


def test_the_searcher_is_not_in_the_results_and_the_order_is_fixed(
    home_feed_api: HomeFeedApiFixture,  # noqa: F811
) -> None:
    me = _person(home_feed_api.dataset, "P001")
    held = [ps.skill_id for ps in home_feed_api.dataset.person_skills if ps.person_id == me.id]
    assert held, "P001 holds no skill in the synthetic data"
    publicly = Counter(ps.skill_id for ps in home_feed_api.dataset.person_skills if ps.is_public)
    skill_id = max(held, key=lambda s: publicly[s])
    with home_feed_api.session_factory() as session, session.begin():
        SqlAlchemyFactRepository(session).toggle_person_skill_visibility(
            me.id, skill_id, is_public=True
        )

    first = _search(home_feed_api, skill_id)
    ids = [item["person"]["personId"] for item in first]  # type: ignore[index]
    assert str(me.id) not in ids
    names = [(item["person"]["displayName"], item["person"]["personId"]) for item in first]  # type: ignore[index]
    assert names == sorted(names)
    assert _search(home_feed_api, skill_id) == first
