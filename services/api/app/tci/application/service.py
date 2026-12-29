"""The member-facing service. Each call is authorised and logged before anything is looked up."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.tci.application.access import AccessGate
from app.tci.application.stores import FeedbackStore, PreferenceStore
from app.tci.domain.context import (
    MAX_SHOWN,
    MemberContext,
    all_recommendations,
    asset_library,
    build_brief,
    explain,
    find_context,
    projects_of,
)
from app.tci.domain.enums import ItemKind
from app.tci.domain.governance import TciAction
from app.tci.domain.models import TciDataset
from app.tci.domain.preferences import (
    DEFAULT_SHOWN_KINDS,
    FeedbackEntry,
    FeedbackLabel,
    FeedbackList,
    Settings,
)
from app.tci.domain.views import (
    AssetLibrary,
    BriefView,
    Explanation,
    ProjectList,
    Recommendation,
    RecommendationList,
)


class NotVisibleError(LookupError):
    """Unknown, or not for this actor. The two are never told apart."""


class ContextService:
    def __init__(
        self,
        dataset: TciDataset,
        gate: AccessGate,
        feedback: FeedbackStore,
        preferences: PreferenceStore,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._dataset = dataset
        self._gate = gate
        self._feedback = feedback
        self._preferences = preferences
        self._now = now

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def _visible(self, action: TciAction, project_id: str) -> MemberContext:
        ctx = find_context(self._dataset, self._actor_id, project_id)
        if ctx is None:
            self._gate.hidden(action, target_id=project_id)
            raise NotVisibleError(project_id)
        return ctx

    def _shown_kinds(self) -> tuple[ItemKind, ...]:
        chosen = self._preferences.shown_kinds(self._actor_id)
        return DEFAULT_SHOWN_KINDS if chosen is None else chosen

    def _find_recommendation(
        self, action: TciAction, recommendation_id: str, *, shown_only: bool = True
    ) -> Recommendation:
        """Only something this member is shown. Anyone else's id is the same as no id.

        A kind the member hid in their settings is not shown, so it is not explained and takes no
        new reaction either. Taking back what they already said stays possible (``shown_only``).
        """
        member = next((m for m in self._dataset.members if m.member_id == self._actor_id), None)
        shown = self._shown_kinds() if shown_only else None
        for membership in member.memberships if member else ():
            ctx = find_context(self._dataset, self._actor_id, membership.project_id)
            if ctx is None:
                continue
            for rec in all_recommendations(self._dataset, ctx):
                if rec.recommendation_id == recommendation_id and (
                    shown is None or rec.item_kind in shown
                ):
                    return rec
        self._gate.hidden(action, target_id=recommendation_id)
        raise NotVisibleError(recommendation_id)

    def assets(self) -> AssetLibrary:
        """The member's own reusable assets. Nothing they may not reuse is listed or counted."""
        self._gate.require(TciAction.VIEW_ASSETS, detail="asset_library")
        return asset_library(self._dataset, self._actor_id)

    def projects(self) -> ProjectList:
        self._gate.require(TciAction.VIEW_PROJECTS)
        return projects_of(self._dataset, self._actor_id)

    def brief(self, project_id: str) -> BriefView:
        self._gate.require(TciAction.VIEW_BRIEF, target_id=project_id)
        return build_brief(self._dataset, self._visible(TciAction.VIEW_BRIEF, project_id))

    def recommendations(self, project_id: str) -> RecommendationList:
        self._gate.require(TciAction.VIEW_RECOMMENDATIONS, target_id=project_id)
        ctx = self._visible(TciAction.VIEW_RECOMMENDATIONS, project_id)
        shown = self._shown_kinds()
        candidates = tuple(
            r for r in all_recommendations(self._dataset, ctx) if r.item_kind in shown
        )
        marked = self._feedback.given_by(self._actor_id, [r.recommendation_id for r in candidates])
        # Only what this member marked wrong goes away, and only from their own list.
        items = tuple(
            r for r in candidates if marked.get(r.recommendation_id) is not FeedbackLabel.WRONG_INFO
        )
        hidden = tuple(r for r in candidates if r not in items)
        return RecommendationList(
            project_id=project_id,
            items=items[:MAX_SHOWN],
            has_more=len(items) > MAX_SHOWN,
            hidden=hidden,
            policy_version=self._dataset.policy_version,
            as_of=self._dataset.as_of,
        )

    def explanation(self, recommendation_id: str) -> Explanation:
        self._gate.require(TciAction.VIEW_EXPLANATION, target_id=recommendation_id)
        rec = self._find_recommendation(TciAction.VIEW_EXPLANATION, recommendation_id)
        return explain(self._dataset, rec)

    def give_feedback(self, recommendation_id: str, label: FeedbackLabel) -> FeedbackEntry:
        """Saved for this member only, replacing what they said before about the same item."""
        self._gate.require(
            TciAction.SUBMIT_FEEDBACK, target_id=recommendation_id, detail="feedback"
        )
        rec = self._find_recommendation(TciAction.SUBMIT_FEEDBACK, recommendation_id)
        self._feedback.put(self._actor_id, rec.recommendation_id, label, self._now())
        return FeedbackEntry(recommendation_id=rec.recommendation_id, label=label)

    def withdraw_feedback(self, recommendation_id: str) -> None:
        """Take back what this member said about one item. Nothing to take back is not an error."""
        self._gate.require(
            TciAction.SUBMIT_FEEDBACK, target_id=recommendation_id, detail="feedback_withdrawn"
        )
        rec = self._find_recommendation(
            TciAction.SUBMIT_FEEDBACK, recommendation_id, shown_only=False
        )
        self._feedback.remove(self._actor_id, rec.recommendation_id)

    def withdraw_all_feedback(self) -> None:
        """Take back everything this member has said. Only theirs; nothing names an item."""
        self._gate.require(TciAction.SUBMIT_FEEDBACK, detail="feedback_withdrawn_all")
        self._feedback.remove_all(self._actor_id)

    def feedback(self, project_id: str) -> FeedbackList:
        """What this member said about what they are shown in this project. Nobody else's."""
        self._gate.require(TciAction.VIEW_FEEDBACK, target_id=project_id, detail="feedback")
        ctx = self._visible(TciAction.VIEW_FEEDBACK, project_id)
        ids = [r.recommendation_id for r in all_recommendations(self._dataset, ctx)]
        given = self._feedback.given_by(self._actor_id, ids)
        return FeedbackList(
            project_id=project_id,
            entries=tuple(
                FeedbackEntry(recommendation_id=i, label=given[i]) for i in sorted(given)
            ),
        )

    def settings(self) -> Settings:
        self._gate.require(TciAction.VIEW_SETTINGS, detail="settings")
        return Settings(shown_kinds=self._shown_kinds())

    def save_settings(self, settings: Settings) -> Settings:
        """Always the caller's own. There is no way to name someone else."""
        self._gate.require(TciAction.EDIT_SETTINGS, detail="settings")
        self._preferences.put_shown_kinds(self._actor_id, settings.shown_kinds, self._now())
        return settings
