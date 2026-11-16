"""100% fictitious demo data (MVP0). Skill IDs are placeholders pending the real skill master."""

from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import (
    AssetKind,
    CollaborationNeed,
    CommunicationChannel,
    EvidenceLevel,
    HardRuleType,
    HumanAiMode,
    Purpose,
    ReuseRights,
    SupportType,
    WorkMode,
)
from app.tste.domain.models import (
    AssetRef,
    CapabilityEvidence,
    CapacityWindow,
    HardRule,
    Period,
    Project,
    RoleRequirement,
    SharedPreference,
    SkillRequirement,
    SupportOffer,
    Task,
    TstePerson,
    WorkContext,
)

AS_OF = date(2026, 11, 9)
PERIOD = Period(start=date(2026, 11, 16), end=date(2027, 1, 31))

CUSTOMER = "ROL-CUSTCOORD"
AI_DESIGN = "TEC-AIDESIGN"
REQUIREMENTS = "FNC-REQDEF"
QA = "ROL-QA"
KNOWLEDGE = "BEH-KNOWLEDGE"


def _skill(skill_id: str, level: EvidenceLevel, *, must_verify: bool = True) -> SkillRequirement:
    return SkillRequirement(skill_id=skill_id, min_evidence_level=level, must_verify=must_verify)


def _evidence(
    evidence_id: str,
    person_id: str,
    skill_id: str,
    level: EvidenceLevel,
    *,
    valid_until: date | None = date(2027, 12, 31),
) -> CapabilityEvidence:
    if level is EvidenceLevel.UNKNOWN:
        return CapabilityEvidence(
            evidence_id=evidence_id, person_id=person_id, skill_id=skill_id, level=level
        )
    return CapabilityEvidence(
        evidence_id=evidence_id,
        person_id=person_id,
        skill_id=skill_id,
        level=level,
        provenance="架空のレビュー済み成果物",
        verified_by="reviewer-demo",
        verified_at=date(2026, 6, 30),
        valid_until=valid_until,
    )


def _capacity(person_id: str, location: str, mode: WorkMode, hours: float) -> CapacityWindow:
    return CapacityWindow(
        capacity_id=f"cap-{person_id}",
        person_id=person_id,
        period=PERIOD,
        available_hours_per_week=hours,
        work_context=WorkContext(
            location=location,
            work_mode=mode,
            channels=(CommunicationChannel.CHAT, CommunicationChannel.MEETING),
        ),
    )


def build_five_person_demo() -> TsteDataset:
    """Osaka: senior A, B + junior C / Nagoya: junior D / Tokyo: junior E (requirements §12.2)."""
    project = Project(
        project_id="pov-demo-001",
        name="福祉AI導入PoV（架空）",
        outcome="福祉相談業務のAI支援プロトタイプを2026年度内に顧客レビューへ提示する",
        period=PERIOD,
        work_locations=("大阪", "名古屋", "東京"),
    )
    roles = (
        RoleRequirement(
            role_id="role-customer",
            project_id=project.project_id,
            title="顧客調整",
            objective="顧客との合意形成と進捗報告",
            period=PERIOD,
            required_skills=(_skill(CUSTOMER, EvidenceLevel.L3),),
            capacity_hours_per_week=10,
        ),
        RoleRequirement(
            role_id="role-ai-design",
            project_id=project.project_id,
            title="AI設計",
            objective="AIアーキテクチャの設計と重要設計のレビュー",
            period=PERIOD,
            required_skills=(_skill(AI_DESIGN, EvidenceLevel.L3),),
            capacity_hours_per_week=16,
            hard_rules=(
                HardRule(
                    rule_type=HardRuleType.CLIENT_ACCESS,
                    description="顧客環境へのアクセス承認が必要",
                    requires_approval=True,
                ),
            ),
            required_review_touchpoints_per_week=2,
            allows_stretch=True,
        ),
        RoleRequirement(
            role_id="role-requirements",
            project_id=project.project_id,
            title="要件定義",
            objective="業務要件の整理と合意",
            period=PERIOD,
            required_skills=(_skill(REQUIREMENTS, EvidenceLevel.L2),),
            capacity_hours_per_week=12,
        ),
        RoleRequirement(
            role_id="role-qa",
            project_id=project.project_id,
            title="QA",
            objective="品質確認とテスト設計",
            period=PERIOD,
            required_skills=(_skill(QA, EvidenceLevel.L2),),
            capacity_hours_per_week=10,
        ),
        RoleRequirement(
            role_id="role-knowledge",
            project_id=project.project_id,
            title="知識移転",
            objective="成果物の標準化とメンバーへの知識移転",
            period=PERIOD,
            required_skills=(_skill(KNOWLEDGE, EvidenceLevel.L3, must_verify=False),),
            capacity_hours_per_week=4,
            is_critical=False,
        ),
    )
    tasks = (
        Task(task_id="task-design", role_id="role-ai-design", title="アーキテクチャ設計"),
        Task(
            task_id="task-design-review",
            role_id="role-ai-design",
            title="設計レビュー",
            dependency_ids=("task-design",),
            reviewer_role_id="role-ai-design",
        ),
        Task(
            task_id="task-qa-plan",
            role_id="role-qa",
            title="テスト計画",
            dependency_ids=("task-design",),
            human_ai_mode=HumanAiMode.HUMAN_WITH_AI,
        ),
    )
    persons = (
        TstePerson(
            person_id="p-a",
            pseudonym="Aさん（架空）",
            current_role="シニアコンサルタント",
            grade_ref="G-senior",
            can_serve_as_approver=True,
        ),
        TstePerson(
            person_id="p-b",
            pseudonym="Bさん（架空）",
            current_role="シニアコンサルタント",
            grade_ref="G-senior",
            can_serve_as_approver=True,
        ),
        TstePerson(
            person_id="p-c",
            pseudonym="Cさん（架空）",
            current_role="ジュニアコンサルタント",
            grade_ref="G-junior",
        ),
        TstePerson(
            person_id="p-d",
            pseudonym="Dさん（架空）",
            current_role="ジュニアコンサルタント",
            grade_ref="G-junior",
        ),
        TstePerson(
            person_id="p-e",
            pseudonym="Eさん（架空）",
            current_role="ジュニアコンサルタント",
            grade_ref="G-junior",
        ),
    )
    evidence = (
        _evidence("ev-a-ai", "p-a", AI_DESIGN, EvidenceLevel.L4),
        _evidence("ev-a-cust", "p-a", CUSTOMER, EvidenceLevel.L4),
        # Expired evidence: must surface as "needs re-confirmation", not "unqualified".
        _evidence("ev-b-ai", "p-b", AI_DESIGN, EvidenceLevel.L3, valid_until=date(2026, 6, 30)),
        _evidence("ev-b-req", "p-b", REQUIREMENTS, EvidenceLevel.L4),
        _evidence("ev-b-kt", "p-b", KNOWLEDGE, EvidenceLevel.L5),
        _evidence("ev-c-req", "p-c", REQUIREMENTS, EvidenceLevel.L2),
        _evidence("ev-c-qa", "p-c", QA, EvidenceLevel.L2),
        _evidence("ev-c-ai", "p-c", AI_DESIGN, EvidenceLevel.L1),
        _evidence("ev-d-qa", "p-d", QA, EvidenceLevel.L3),
        # No evidence registered yet: unknown, which is not the same as "cannot do it".
        _evidence("ev-d-req", "p-d", REQUIREMENTS, EvidenceLevel.UNKNOWN),
        _evidence("ev-e-cust", "p-e", CUSTOMER, EvidenceLevel.L2),
        _evidence("ev-e-ai", "p-e", AI_DESIGN, EvidenceLevel.UNKNOWN),
    )
    capacity = (
        _capacity("p-a", "大阪", WorkMode.HYBRID, 20),
        _capacity("p-b", "大阪", WorkMode.ONSITE, 12),
        _capacity("p-c", "大阪", WorkMode.HYBRID, 30),
        _capacity("p-d", "名古屋", WorkMode.REMOTE, 30),
        _capacity("p-e", "東京", WorkMode.HYBRID, 30),
    )
    preferences = (
        SharedPreference(
            preference_id="pref-c",
            person_id="p-c",
            disclosure_scope=(Purpose.SCENARIO_COMPARISON,),
            career_goals=("AI設計の経験を積みたい",),
            stretch_skill_ids=(AI_DESIGN,),
            collaboration_needs=(CollaborationNeed.FREQUENT_REVIEW_PREFERRED,),
            review_touchpoints_per_week=2,
        ),
        # Recorded but NOT disclosed for any purpose: must never influence a scenario (HC-T6).
        SharedPreference(
            preference_id="pref-d",
            person_id="p-d",
            disclosure_scope=(),
            career_goals=("非公開",),
        ),
    )
    offers = (
        SupportOffer(
            offer_id="offer-b-mentor",
            expert_person_id="p-b",
            skill_ids=(KNOWLEDGE, REQUIREMENTS),
            support_type=SupportType.MENTOR,
            max_hours_per_week=3,
        ),
        SupportOffer(
            offer_id="offer-a-ai-review",
            expert_person_id="p-a",
            skill_ids=(AI_DESIGN,),
            support_type=SupportType.REVIEW,
            max_hours_per_week=3,
        ),
    )
    assets = (
        AssetRef(
            asset_id="asset-km-template",
            name="ナレッジ移転テンプレート（架空）",
            kind=AssetKind.TEMPLATE,
            capability_ids=(KNOWLEDGE,),
            owner_ref="知識共有チーム（架空）",
            reuse_rights=ReuseRights.PERMITTED,
            approved_at=date(2026, 10, 1),
            expires_at=date(2027, 12, 31),
        ),
        AssetRef(
            asset_id="asset-wiki-agent",
            name="Wiki 整理 Agent（架空）",
            kind=AssetKind.AGENT,
            capability_ids=(KNOWLEDGE,),
            owner_ref="Copilot CoE（架空）",
            maturity="pilot",
            reuse_rights=ReuseRights.UNKNOWN,
        ),
        AssetRef(
            asset_id="asset-customer-agent",
            name="顧客調整ドラフト Agent（架空）",
            kind=AssetKind.AGENT,
            capability_ids=(CUSTOMER,),
            owner_ref="Copilot CoE（架空）",
            reuse_rights=ReuseRights.REQUIRES_APPROVAL,
        ),
        AssetRef(
            asset_id="asset-restricted-proposal",
            name="顧客X向け提案書（再利用不可・架空）",
            kind=AssetKind.IP,
            capability_ids=(CUSTOMER,),
            owner_ref="別案件チーム（架空）",
            classification="confidential",
            reuse_rights=ReuseRights.NOT_PERMITTED,
        ),
    )
    return TsteDataset(
        projects=(project,),
        roles=roles,
        tasks=tasks,
        persons=persons,
        evidence=evidence,
        capacity=capacity,
        preferences=preferences,
        support_offers=offers,
        assets=assets,
    )
