from fastapi import APIRouter

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.infrastructure.persistence.repositories import SqlAlchemyFactRepository
from app.models.project_compatibility import SkillSchema, SkillsResponseSchema

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("", response_model=SkillsResponseSchema, summary="List all available skills")
def list_skills(
    _current_person_id: CurrentPersonId, session: DatabaseSession
) -> SkillsResponseSchema:
    repo = SqlAlchemyFactRepository(session)
    skills = repo.list_skills()
    return SkillsResponseSchema(
        skills=[SkillSchema(skill_id=s.id, name=s.name) for s in skills]
    )
