import csv
import io
import json
from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import EvidenceLevel, Purpose
from app.tste.domain.models import (
    CapabilityEvidence,
    HardRule,
    Period,
    RoleRequirement,
    SkillRequirement,
)

ROLE_COLUMNS = (
    "role_id",
    "project_id",
    "title",
    "objective",
    "start",
    "end",
    "capacity_hours_per_week",
    "required_review_touchpoints_per_week",
    "is_critical",
    "allows_stretch",
    "required_skills",
    "hard_rules",
)
EVIDENCE_COLUMNS = (
    "evidence_id",
    "person_id",
    "skill_id",
    "level",
    "provenance",
    "verified_by",
    "verified_at",
    "valid_until",
    "allowed_purposes",
)


def dataset_to_json(dataset: TsteDataset) -> str:
    return dataset.model_dump_json(indent=2)


def dataset_from_json(payload: str) -> TsteDataset:
    return TsteDataset.model_validate_json(payload)


def _json_cell(items: tuple[SkillRequirement, ...] | tuple[HardRule, ...]) -> str:
    return json.dumps([item.model_dump(mode="json") for item in items], ensure_ascii=False)


def roles_to_csv(roles: tuple[RoleRequirement, ...]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=ROLE_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for role in roles:
        writer.writerow(
            {
                "role_id": role.role_id,
                "project_id": role.project_id,
                "title": role.title,
                "objective": role.objective,
                "start": role.period.start.isoformat(),
                "end": role.period.end.isoformat(),
                "capacity_hours_per_week": role.capacity_hours_per_week,
                "required_review_touchpoints_per_week": role.required_review_touchpoints_per_week,
                "is_critical": str(role.is_critical).lower(),
                "allows_stretch": str(role.allows_stretch).lower(),
                "required_skills": _json_cell(role.required_skills),
                "hard_rules": _json_cell(role.hard_rules),
            }
        )
    return buffer.getvalue()


def roles_from_csv(payload: str) -> tuple[RoleRequirement, ...]:
    reader = csv.DictReader(io.StringIO(payload))
    roles = []
    for row in reader:
        roles.append(
            RoleRequirement(
                role_id=row["role_id"],
                project_id=row["project_id"],
                title=row["title"],
                objective=row["objective"],
                period=Period(
                    start=date.fromisoformat(row["start"]), end=date.fromisoformat(row["end"])
                ),
                capacity_hours_per_week=float(row["capacity_hours_per_week"]),
                required_review_touchpoints_per_week=int(
                    row["required_review_touchpoints_per_week"]
                ),
                is_critical=row["is_critical"] == "true",
                allows_stretch=row["allows_stretch"] == "true",
                required_skills=tuple(
                    SkillRequirement.model_validate(item)
                    for item in json.loads(row["required_skills"])
                ),
                hard_rules=tuple(
                    HardRule.model_validate(item) for item in json.loads(row["hard_rules"])
                ),
            )
        )
    return tuple(roles)


def evidence_to_csv(evidence: tuple[CapabilityEvidence, ...]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EVIDENCE_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for item in evidence:
        writer.writerow(
            {
                "evidence_id": item.evidence_id,
                "person_id": item.person_id,
                "skill_id": item.skill_id,
                "level": item.level.value,
                "provenance": item.provenance or "",
                "verified_by": item.verified_by or "",
                "verified_at": item.verified_at.isoformat() if item.verified_at else "",
                "valid_until": item.valid_until.isoformat() if item.valid_until else "",
                "allowed_purposes": "|".join(p.value for p in item.allowed_purposes),
            }
        )
    return buffer.getvalue()


def evidence_from_csv(payload: str) -> tuple[CapabilityEvidence, ...]:
    reader = csv.DictReader(io.StringIO(payload))
    return tuple(
        CapabilityEvidence(
            evidence_id=row["evidence_id"],
            person_id=row["person_id"],
            skill_id=row["skill_id"],
            level=EvidenceLevel(row["level"]),
            provenance=row["provenance"] or None,
            verified_by=row["verified_by"] or None,
            verified_at=date.fromisoformat(row["verified_at"]) if row["verified_at"] else None,
            valid_until=date.fromisoformat(row["valid_until"]) if row["valid_until"] else None,
            allowed_purposes=tuple(
                Purpose(value) for value in row["allowed_purposes"].split("|") if value
            ),
        )
        for row in reader
    )
