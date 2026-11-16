"""Manual team edits (FR-038): every edit is re-checked against all hard constraints."""

from datetime import date

from app.tste.domain.assemble import assemble
from app.tste.domain.base import TsteModel
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.evaluation import ConstraintResult, Evaluation
from app.tste.domain.metrics import compute_metrics
from app.tste.domain.models import SupportRequest
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.scenario import ObjectiveMetrics


class TeamEditResult(TsteModel):
    proposal: TeamProposal
    support_plan: tuple[SupportRequest, ...]
    evaluation: Evaluation
    metrics: ObjectiveMetrics
    # Only a fully confirmed team may be marked executable. Violations can be seen and fixed,
    # but never saved as executable (AT-10).
    can_mark_executable: bool
    blocking: tuple[ConstraintResult, ...]


def evaluate_team(dataset: TsteDataset, proposal: TeamProposal, as_of: date) -> TeamEditResult:
    assembled = assemble(dataset, proposal, as_of)
    return TeamEditResult(
        proposal=proposal,
        support_plan=assembled.support_plan,
        evaluation=assembled.evaluation,
        metrics=compute_metrics(
            assembled.dataset,
            proposal,
            assembled.dataset.support_requests,
            assembled.evaluation,
            as_of,
        ),
        can_mark_executable=assembled.evaluation.is_executable,
        blocking=assembled.evaluation.failures,
    )
