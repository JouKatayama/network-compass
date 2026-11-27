"""The member-facing reads. Each one is authorised and logged before anything is looked up."""

from app.tci.application.access import AccessGate
from app.tci.domain.context import (
    MAX_SHOWN,
    all_recommendations,
    build_brief,
    explain,
    find_context,
    projects_of,
)
from app.tci.domain.governance import TciAction
from app.tci.domain.models import TciDataset
from app.tci.domain.views import BriefView, Explanation, ProjectList, RecommendationList


class NotVisibleError(LookupError):
    """Unknown, or not for this actor. The two are never told apart."""


class ContextService:
    def __init__(self, dataset: TciDataset, gate: AccessGate) -> None:
        self._dataset = dataset
        self._gate = gate

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def projects(self) -> ProjectList:
        self._gate.require(TciAction.VIEW_PROJECTS)
        return projects_of(self._dataset, self._actor_id)

    def brief(self, project_id: str) -> BriefView:
        self._gate.require(TciAction.VIEW_BRIEF, target_id=project_id)
        ctx = find_context(self._dataset, self._actor_id, project_id)
        if ctx is None:
            self._gate.hidden(TciAction.VIEW_BRIEF, target_id=project_id)
            raise NotVisibleError(project_id)
        return build_brief(self._dataset, ctx)

    def recommendations(self, project_id: str) -> RecommendationList:
        self._gate.require(TciAction.VIEW_RECOMMENDATIONS, target_id=project_id)
        ctx = find_context(self._dataset, self._actor_id, project_id)
        if ctx is None:
            self._gate.hidden(TciAction.VIEW_RECOMMENDATIONS, target_id=project_id)
            raise NotVisibleError(project_id)
        items = all_recommendations(self._dataset, ctx)
        return RecommendationList(
            project_id=project_id,
            items=items[:MAX_SHOWN],
            has_more=len(items) > MAX_SHOWN,
            policy_version=self._dataset.policy_version,
            as_of=self._dataset.as_of,
        )

    def explanation(self, recommendation_id: str) -> Explanation:
        self._gate.require(TciAction.VIEW_EXPLANATION, target_id=recommendation_id)
        member = next((m for m in self._dataset.members if m.member_id == self._actor_id), None)
        for membership in member.memberships if member else ():
            ctx = find_context(self._dataset, self._actor_id, membership.project_id)
            if ctx is None:
                continue
            for rec in all_recommendations(self._dataset, ctx):
                if rec.recommendation_id == recommendation_id:
                    return explain(self._dataset, rec)
        self._gate.hidden(TciAction.VIEW_EXPLANATION, target_id=recommendation_id)
        raise NotVisibleError(recommendation_id)
