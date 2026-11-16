"""When an existing asset may be used, and where it could help (ADR-013, PROS-FR-030).

Assets are advisory. They never make a failed or unconfirmed qualification pass: the people
on the team still have to meet it, and a person still reviews what an agent drafts.
"""

import hashlib
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import Purpose, ReuseRights
from app.tste.domain.evaluation import Evaluation, SkillCoverageStatus
from app.tste.domain.models import AssetRef


class AssetAvailability(StrEnum):
    USABLE = "usable"
    REQUIRES_APPROVAL = "requires_approval"
    PENDING_CONFIRMATION = "pending_confirmation"
    BLOCKED = "blocked"


def availability(asset: AssetRef, as_of: date) -> AssetAvailability:
    """Only a permitted, approved, unexpired asset is usable. Unknown is never usable."""
    if asset.expires_at is not None and asset.expires_at < as_of:
        return AssetAvailability.BLOCKED
    if Purpose.SCENARIO_COMPARISON not in asset.allowed_purposes:
        return AssetAvailability.BLOCKED
    if asset.reuse_rights is ReuseRights.NOT_PERMITTED:
        return AssetAvailability.BLOCKED
    if asset.reuse_rights is ReuseRights.REQUIRES_APPROVAL:
        return AssetAvailability.REQUIRES_APPROVAL
    if asset.reuse_rights is ReuseRights.UNKNOWN:
        return AssetAvailability.PENDING_CONFIRMATION
    approved = asset.approved_at is not None and asset.approved_at <= as_of
    return AssetAvailability.USABLE if approved else AssetAvailability.PENDING_CONFIRMATION


def is_visible(asset: AssetRef, as_of: date) -> bool:
    """A blocked asset must not be named, listed or even confirmed to exist."""
    return availability(asset, as_of) is not AssetAvailability.BLOCKED


def blocked_ref(asset_id: str) -> str:
    return "asset-ref-" + hashlib.sha256(asset_id.encode()).hexdigest()[:8]


@dataclass(frozen=True)
class AssetFit:
    asset: AssetRef
    role_id: str
    skill_id: str
    availability: AssetAvailability


_OPEN = (
    SkillCoverageStatus.UNCONFIRMED,
    SkillCoverageStatus.BELOW_REQUIRED,
    SkillCoverageStatus.SUPPORTED_STRETCH,
)


def fits_for_open_skills(
    dataset: TsteDataset, evaluation: Evaluation, as_of: date
) -> tuple[AssetFit, ...]:
    """Assets whose capability matches a skill the assignee has not yet fully shown."""
    found: dict[tuple[str, str], AssetFit] = {}
    for coverage in evaluation.coverage:
        if coverage.assignee_id is None:
            continue
        for skill in coverage.skills:
            if skill.status not in _OPEN:
                continue
            for asset in sorted(dataset.assets, key=lambda a: a.asset_id):
                if skill.skill_id in asset.capability_ids:
                    found.setdefault(
                        (coverage.role_id, asset.asset_id),
                        AssetFit(
                            asset, coverage.role_id, skill.skill_id, availability(asset, as_of)
                        ),
                    )
    return tuple(found[key] for key in sorted(found))
