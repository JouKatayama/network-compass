from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.api.errors import ApiError
from app.infrastructure.persistence.repositories import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.business_networking import (
    BusinessNetworkingCandidatesSchema,
    BusinessNetworkingPersonSchema,
)
from app.models.errors import ErrorResponseSchema

router = APIRouter(prefix="/me/business-networking-candidates", tags=["business-networking"])

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {
        "model": ErrorResponseSchema,
        "description": "Authentication or development persona is unavailable.",
    },
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponseSchema,
        "description": "The requested skill was not found.",
    },
    status.HTTP_422_UNPROCESSABLE_CONTENT: {
        "model": ErrorResponseSchema,
        "description": "The development persona header is invalid.",
    },
    status.HTTP_500_INTERNAL_SERVER_ERROR: {
        "model": ErrorResponseSchema,
        "description": "Unexpected safe server error.",
    },
}

_DIRECT_THRESHOLD = 0.5
_NURTURE_THRESHOLD = 0.4
_MAX_PER_TIER = 5


@router.get(
    "",
    response_model=BusinessNetworkingCandidatesSchema,
    responses=ERROR_RESPONSES,
    summary="Get business networking candidates for a skill domain",
)
def get_business_networking_candidates(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
    skill_id: Annotated[UUID, Query(description="Target skill domain UUID")],
) -> BusinessNetworkingCandidatesSchema:
    fact_repo = SqlAlchemyFactRepository(session)
    profile_repo = SqlAlchemyRelationshipProfileRepository(session)

    # Resolve skill name
    skills = {s.id: s for s in fact_repo.list_skills()}
    target_skill = skills.get(skill_id)
    if target_skill is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "SKILL_NOT_FOUND",
            "The requested skill was not found.",
        )

    # Build lookup structures
    skill_by_id = {s.id: s.name for s in skills.values()}
    skill_names_by_person_id: dict[UUID, list[str]] = {}
    for ps in fact_repo.list_person_skills():
        if not ps.is_public:
            continue
        name = skill_by_id.get(ps.skill_id)
        if name is not None:
            skill_names_by_person_id.setdefault(ps.person_id, []).append(name)

    # Persons with the target skill (excluding self)
    persons_with_skill = {
        ps.person_id
        for ps in fact_repo.list_person_skills()
        if ps.skill_id == skill_id and ps.is_public and ps.person_id != current_person_id
    }
    if not persons_with_skill:
        return BusinessNetworkingCandidatesSchema(skill_name=target_skill.name)

    # Build profile map
    all_profiles = profile_repo.list_all()
    strength_by_pair: dict[tuple[UUID, UUID], float] = {}
    direct_connection_ids: set[UUID] = set()  # all persons with any direct profile

    for profile in all_profiles:
        a, b = profile.pair.person_a_id, profile.pair.person_b_id
        strength_by_pair[(a, b)] = profile.relationship_strength
        strength_by_pair[(b, a)] = profile.relationship_strength
        if a == current_person_id:
            direct_connection_ids.add(b)
        elif b == current_person_id:
            direct_connection_ids.add(a)

    # Person metadata
    people = {p.id: p for p in fact_repo.list_people()}
    orgs = {o.id: o for o in fact_repo.list_organization_units()}

    def _build_person_schema(
        person_id: UUID,
        tier: str,
        reason_text: str,
    ) -> BusinessNetworkingPersonSchema:
        person = people.get(person_id)
        if person is None:
            return BusinessNetworkingPersonSchema(
                person_id=person_id,
                display_name=str(person_id),
                tier=tier,  # type: ignore[arg-type]
                reason_text=reason_text,
            )
        org = (
            orgs.get(person.primary_organization_unit_id)
            if person.primary_organization_unit_id
            else None
        )
        return BusinessNetworkingPersonSchema(
            person_id=person_id,
            display_name=person.display_name,
            role=person.role,
            organization_name=org.name if org else None,
            avatar_url=person.avatar_url,
            skill_names=skill_names_by_person_id.get(person_id, []),
            tier=tier,  # type: ignore[arg-type]
            reason_text=reason_text,
        )

    direct: list[BusinessNetworkingPersonSchema] = []
    intro: list[BusinessNetworkingPersonSchema] = []
    nurture: list[BusinessNetworkingPersonSchema] = []

    for person_id in persons_with_skill:
        strength = strength_by_pair.get((current_person_id, person_id))

        if strength is not None and strength >= _DIRECT_THRESHOLD:
            direct.append(
                _build_person_schema(
                    person_id,
                    "direct",
                    "すでに信頼関係があります。直接声をかけてみましょう。",
                )
            )
        elif strength is not None and strength >= _NURTURE_THRESHOLD:
            # Mid-range: classify as intro if there's a mutual strong connection
            mutual = any(
                strength_by_pair.get((current_person_id, mid), 0) >= _DIRECT_THRESHOLD
                and strength_by_pair.get((mid, person_id), 0) >= _NURTURE_THRESHOLD
                for mid in direct_connection_ids
                if mid != person_id
            )
            if mutual:
                intro.append(
                    _build_person_schema(
                        person_id,
                        "intro",
                        "共通のつながりを通じて紹介してもらえる可能性があります。",
                    )
                )
            else:
                nurture.append(
                    _build_person_schema(
                        person_id,
                        "nurture",
                        "まだ浅い関係ですが、今から接点を増やしておくと将来の協力関係が生まれやすくなります。",
                    )
                )
        elif strength is not None:
            # Weak direct tie
            nurture.append(
                _build_person_schema(
                    person_id,
                    "nurture",
                    "まだ浅い関係ですが、今から接点を増やしておくと将来の協力関係が生まれやすくなります。",
                )
            )
        else:
            # No direct profile — check if 2-hop reachable
            mutual = any(
                strength_by_pair.get((current_person_id, mid), 0) >= _DIRECT_THRESHOLD
                and strength_by_pair.get((mid, person_id), 0) >= _NURTURE_THRESHOLD
                for mid in direct_connection_ids
                if mid != person_id
            )
            if mutual:
                intro.append(
                    _build_person_schema(
                        person_id,
                        "intro",
                        "共通のつながりを通じて紹介してもらえる可能性があります。",
                    )
                )
            else:
                nurture.append(
                    _build_person_schema(
                        person_id,
                        "nurture",
                        "直接のつながりはまだありませんが、スキルが合致しています。接点を作るところから始めましょう。",
                    )
                )

    # Sort each tier by skill count desc, cap at _MAX_PER_TIER
    def sort_key(p: BusinessNetworkingPersonSchema) -> int:
        return -len(p.skill_names)

    return BusinessNetworkingCandidatesSchema(
        skill_name=target_skill.name,
        direct=sorted(direct, key=sort_key)[:_MAX_PER_TIER],
        intro=sorted(intro, key=sort_key)[:_MAX_PER_TIER],
        nurture=sorted(nurture, key=sort_key)[:_MAX_PER_TIER],
    )
