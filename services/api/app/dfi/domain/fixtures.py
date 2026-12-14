"""A synthetic policy for the demo. Not an Accenture authority scheme, not a real approval limit."""

from datetime import UTC, date, datetime

from app.dfi.domain.delegation import Delegation
from app.dfi.domain.enums import JudgmentLevel
from app.dfi.domain.policy import PolicyRule, PolicySet
from app.dfi.domain.policy_copy import CopySource, PolicyCopy
from app.dfi.domain.sources import SourceCatalog, SourceEntry
from app.dfi.domain.work import Task, WorkKind

_FROM = date(2026, 1, 1)

SYNTHETIC_POLICY_V1 = PolicySet(
    version="dfi-policy-v1",
    formal_gate_rule_id="synthetic-gate-l4",
    rules=(
        PolicyRule(
            rule_id="synthetic-policy-l1-01",
            decision_type="internal_doc_structure",
            level=JudgmentLevel.L1,
            owner_role="requester",
            valid_from=_FROM,
        ),
        PolicyRule(
            rule_id="synthetic-policy-l2-01",
            decision_type="peer_design_review",
            level=JudgmentLevel.L2,
            owner_role="peer_reviewer",
            valid_from=_FROM,
        ),
        PolicyRule(
            rule_id="synthetic-policy-l3-01",
            decision_type="verification_scope_change",
            level=JudgmentLevel.L3,
            owner_role="pl",
            escalation_owner_role="sponsor",
            confirm_conditions=("利用条件を確認すること",),
            valid_from=_FROM,
        ),
        PolicyRule(
            rule_id="synthetic-policy-l3-02",
            decision_type="priority_change",
            level=JudgmentLevel.L3,
            owner_role="pl",
            valid_from=_FROM,
        ),
    ),
)

# Titles are invented. Who may read what differs on purpose, so the screens can show the effect.
_EVERYONE = ("member", "pl", "peer_reviewer", "sponsor")

SYNTHETIC_SOURCES_V1 = SourceCatalog(
    entries=(
        SourceEntry(source_id="src-demo-procedure", title="検証手順書（合成）", readers=_EVERYONE),
        SourceEntry(
            source_id="src-demo-risk-memo",
            title="リスク整理メモ（合成）",
            readers=("pl", "sponsor"),
        ),
        SourceEntry(
            source_id="src-demo-sponsor-note",
            title="スポンサー向け方針メモ（合成）",
            readers=("sponsor",),
        ),
    )
)

# Work kinds are set by hand here, as the PL would. task-03 is left unset on purpose: nobody said
# what it depends on, so it is blocked rather than guessed.
SYNTHETIC_TASKS_V1 = (
    Task(
        task_id="task-01",
        project_ref="project-demo-a",
        title="検証手順書の下書き（合成）",
        work_kind=WorkKind.PREPARATION,
    ),
    Task(
        task_id="task-02",
        project_ref="project-demo-a",
        title="データセットBの検証実行（合成）",
        work_kind=WorkKind.DEPENDENT,
    ),
    Task(task_id="task-03", project_ref="project-demo-a", title="環境構築の確認（合成）"),
)

# One live delegation for the demo: a PL's reviews may be done by the demo peer reviewer, for one
# project, up to L3, within a window. Nothing else makes anyone a delegate.
SYNTHETIC_DELEGATIONS_V1 = (
    Delegation(
        delegation_id="del-demo-1",
        delegator_role="pl",
        delegate_ref="demo-peer-reviewer",
        project_ref="project-demo-a",
        max_level=JudgmentLevel.L3,
        valid_from=datetime(2026, 11, 1, tzinfo=UTC),
        valid_until=datetime(2030, 12, 31, tzinfo=UTC),
        basis="PL 不在期間の代理（合成）",
    ),
)

# The copy the tool starts with. It is not a copy of any real record: the label says so.
SYNTHETIC_COPY_V1 = PolicyCopy(
    source=CopySource(
        source_label="合成データ（組織の正本の写しではありません）",
        source_version="synthetic-v1",
        source_updated_on=date(2026, 11, 1),
        copied_on=date(2026, 11, 1),
        data_class="synthetic",
    ),
    policy=SYNTHETIC_POLICY_V1,
    delegations=SYNTHETIC_DELEGATIONS_V1,
)
