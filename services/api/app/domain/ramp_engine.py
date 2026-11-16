from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID

from app.domain.entities import Person
from app.domain.enums import HireType, RelationshipState


class NetworkRampPhase(StrEnum):
    BELONG = "BELONG"
    LEARN_CONNECT = "LEARN_CONNECT"
    EXPAND = "EXPAND"
    ACTIVATE = "ACTIVATE"
    LAND_CONNECT = "LAND_CONNECT"


PHASE_LABELS: dict[NetworkRampPhase, str] = {
    NetworkRampPhase.BELONG: "所属フェーズ",
    NetworkRampPhase.LEARN_CONNECT: "学び・つながりフェーズ",
    NetworkRampPhase.EXPAND: "拡張フェーズ",
    NetworkRampPhase.ACTIVATE: "活性化フェーズ",
    NetworkRampPhase.LAND_CONNECT: "定着・つながりフェーズ",
}

PHASE_INSIGHTS: dict[NetworkRampPhase, str] = {
    NetworkRampPhase.BELONG: "今週、チームの誰かに話しかけてみましょう",
    NetworkRampPhase.LEARN_CONNECT: "週に 1 人、新しい人とつながることを目標にしてみましょう",
    NetworkRampPhase.EXPAND: "プロジェクト外の人にも声をかけてみましょう",
    NetworkRampPhase.ACTIVATE: "あなたのネットワークを活かして、誰かの橋渡しをしてみましょう",
    NetworkRampPhase.LAND_CONNECT: "まずはチームメンバーに挨拶してみましょう",
}

_ACTIVE_STATES = frozenset({RelationshipState.ACTIVE, RelationshipState.CLOSE})
_ELIGIBILITY_DAYS = 365
_POPULAR_THRESHOLD = 5


@dataclass(frozen=True, slots=True)
class RampCandidate:
    person_id: UUID
    score: int
    reason_codes: tuple[str, ...]


class RampEngine:
    def determine_phase(
        self,
        person: Person,
        active_relationship_count: int,
        *,
        reference_date: date,
    ) -> NetworkRampPhase | None:
        if person.hire_type not in (HireType.GRADUATE, HireType.EXPERIENCED):
            return None
        days_since_join = (reference_date - person.joined_at.date()).days
        if days_since_join >= _ELIGIBILITY_DAYS:
            return None
        if person.hire_type == HireType.GRADUATE:
            return self._graduate_phase(days_since_join, active_relationship_count)
        return self._experienced_phase(days_since_join, active_relationship_count)

    def build_insight(self, phase: NetworkRampPhase) -> str:
        return PHASE_INSIGHTS[phase]

    def score_ramp_candidates(
        self,
        current_person: Person,
        candidates: list[Person],
        communities_by_person: dict[UUID, frozenset[UUID]],
        active_close_counts: dict[UUID, int],
    ) -> list[RampCandidate]:
        current_communities = communities_by_person.get(current_person.id, frozenset())
        current_org = current_person.primary_organization_unit_id

        scored: list[RampCandidate] = []
        for candidate in candidates:
            score = 0
            reason_codes: list[str] = []

            if current_org is not None and candidate.primary_organization_unit_id == current_org:
                score += 3
                reason_codes.append("ORG_PROXIMITY")

            candidate_communities = communities_by_person.get(candidate.id, frozenset())
            shared = len(current_communities & candidate_communities)
            if shared > 0:
                score += shared * 2
                reason_codes.append("COMMON_COMMUNITY")

            if active_close_counts.get(candidate.id, 0) >= _POPULAR_THRESHOLD:
                score += 1
                reason_codes.append("MUTUAL_CONNECTION")

            scored.append(
                RampCandidate(
                    person_id=candidate.id,
                    score=score,
                    reason_codes=tuple(reason_codes),
                )
            )

        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:3]

    @staticmethod
    def _graduate_phase(days: int, active_count: int) -> NetworkRampPhase:
        if days < 30:
            return NetworkRampPhase.BELONG
        if days < 90 and active_count < 5:
            return NetworkRampPhase.LEARN_CONNECT
        if days >= 180 and active_count >= 5:
            return NetworkRampPhase.ACTIVATE
        return NetworkRampPhase.EXPAND

    @staticmethod
    def _experienced_phase(days: int, active_count: int) -> NetworkRampPhase:
        if days < 30:
            return NetworkRampPhase.LAND_CONNECT
        if days < 90:
            return NetworkRampPhase.EXPAND
        if active_count >= 3:
            return NetworkRampPhase.ACTIVATE
        return NetworkRampPhase.EXPAND
