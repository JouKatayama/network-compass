from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.api.errors import ApiError
from app.domain.entities import PersonSkill
from app.infrastructure.persistence.repositories import SqlAlchemyFactRepository
from app.models.people import NamedContextSchema, PersonIdentitySchema
from app.models.scout import ScoutPersonSchema, ScoutSearchResponseSchema, ScoutSkillSchema

router = APIRouter(prefix="/scout", tags=["scout"])


@router.get(
    "/search",
    response_model=ScoutSearchResponseSchema,
    summary="Find people who have opted-in to share a specific skill (Layer B)",
)
def scout_search(
    skill_id: Annotated[UUID, Query(alias="skillId")],
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> ScoutSearchResponseSchema:
    repo = SqlAlchemyFactRepository(session)

    skills_by_id = {s.id: s for s in repo.list_skills()}
    if skill_id not in skills_by_id:
        raise ApiError(status.HTTP_404_NOT_FOUND, "SKILL_NOT_FOUND", "Skill not found.")

    skill = skills_by_id[skill_id]
    person_ids = repo.list_people_with_public_skill(skill_id)

    if not person_ids:
        return ScoutSearchResponseSchema(items=[], skill_name=skill.name)

    people_by_id = {p.id: p for p in repo.list_people()}
    org_by_id = {u.id: u for u in repo.list_organization_units()}
    all_skills = repo.list_person_skills()
    public_skills_by_person: dict[UUID, list[PersonSkill]] = {}
    for ps in all_skills:
        if ps.is_public:
            public_skills_by_person.setdefault(ps.person_id, []).append(ps)

    items: list[ScoutPersonSchema] = []
    for pid in person_ids:
        person = people_by_id.get(pid)
        # The searcher is not one of the people they are looking for (FR-NET-10.3).
        if person is None or pid == current_person_id:
            continue
        org = (
            org_by_id.get(person.primary_organization_unit_id)
            if person.primary_organization_unit_id
            else None
        )
        public_skills = [
            ScoutSkillSchema(skill_id=ps.skill_id, name=skills_by_id[ps.skill_id].name)
            for ps in public_skills_by_person.get(pid, [])
            if ps.skill_id in skills_by_id
        ]
        items.append(
            ScoutPersonSchema(
                person=PersonIdentitySchema(
                    person_id=person.id,
                    display_name=person.display_name,
                    role=person.role,
                    organization=NamedContextSchema(id=org.id, name=org.name) if org else None,
                    location=person.location,
                    avatar_url=person.avatar_url,
                ),
                public_skills=public_skills,
            )
        )

    # A fixed, neutral order: by name, then id. Nothing here ranks people (FR-NET-10.2).
    items.sort(key=lambda item: (item.person.display_name, str(item.person.person_id)))
    return ScoutSearchResponseSchema(items=items, skill_name=skill.name)
