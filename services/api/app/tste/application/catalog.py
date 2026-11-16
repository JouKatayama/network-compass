"""Fictitious datasets available in MVP0. Real data requires the approvals in ADR-011."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from app.tste.fixtures.extended import build_extended_demo


@dataclass(frozen=True)
class CatalogEntry:
    dataset_id: str
    name: str
    description: str
    build: Callable[[], TsteDataset]
    as_of: date = AS_OF
    current_team: TeamProposal | None = None


DISTRIBUTED_TEAM = TeamProposal(
    assignments=(
        Assignment(role_id="role-customer", person_id="p-c"),
        Assignment(role_id="role-ai-design", person_id="p-a"),
        Assignment(role_id="role-requirements", person_id="p-b"),
        Assignment(role_id="role-qa", person_id="p-d"),
        Assignment(role_id="role-knowledge", person_id="p-e"),
    )
)

DEFAULT_CATALOG: dict[str, CatalogEntry] = {
    entry.dataset_id: entry
    for entry in (
        CatalogEntry(
            dataset_id="demo-five",
            name="5人デモ（大阪3・名古屋1・東京1）",
            description="顧客調整・AI設計・要件・QA・知識移転の5 Role。架空データ。",
            build=build_five_person_demo,
            current_team=DISTRIBUTED_TEAM,
        ),
        CatalogEntry(
            dataset_id="demo-extended",
            name="PoV規模デモ（15名・3案件・12 Role）",
            description="PoV規模の架空データ。Stretch を許可する Role は含まない。",
            build=build_extended_demo,
        ),
    )
}
