from datetime import UTC, datetime, timedelta

from app.dfi.domain.enums import JudgmentStatus, RiskFlag
from app.dfi.domain.fixtures import SYNTHETIC_POLICY_V1
from app.dfi.domain.flow import submit
from app.dfi.domain.request import JudgmentRequest, Reviewer

POLICY = SYNTHETIC_POLICY_V1
NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)
DUE = NOW + timedelta(days=2)

REQUESTER = "m-requester"
PL = Reviewer(reviewer_ref="m-pl", role="pl")
SPONSOR = Reviewer(reviewer_ref="m-sponsor", role="sponsor")
PEER = Reviewer(reviewer_ref="m-peer", role="peer_reviewer")


def draft(
    decision_type: str = "verification_scope_change",
    *,
    risk_flags: tuple[RiskFlag, ...] = (),
    due_at: datetime = DUE,
) -> JudgmentRequest:
    return JudgmentRequest(
        request_id="req-1",
        project_ref="project-demo-a",
        task_ref="task-02",
        requester_ref=REQUESTER,
        question="合成データの検証対象を追加するか",
        decision_type=decision_type,
        risk_flags=risk_flags,
        due_at=due_at,
    )


def pending(
    decision_type: str = "verification_scope_change",
    *,
    risk_flags: tuple[RiskFlag, ...] = (),
    due_at: datetime = DUE,
) -> JudgmentRequest:
    moved = submit(
        draft(decision_type, risk_flags=risk_flags, due_at=due_at),
        actor_ref=REQUESTER,
        policy=POLICY,
        now=NOW,
    ).request
    assert moved.status is JudgmentStatus.PENDING_REVIEW
    return moved
