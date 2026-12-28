"""Scenario generation pipeline (requirements §5.4, §9.2). Output is always a proposal."""

import hashlib
import time
from collections.abc import Callable
from datetime import date

from app.tste.domain.assemble import Assembled, assemble
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.explain import build_explanation
from app.tste.domain.extended import pick_extended
from app.tste.domain.metrics import compute_metrics
from app.tste.domain.operating import improve_work_context
from app.tste.domain.pareto import pareto_front, purpose_preference
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.realign import build_realign
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode
from app.tste.domain.scenario import (
    RULES_VERSION,
    SEARCH_VERSION,
    GenerationFailure,
    ObjectiveMetrics,
    Pin,
    RunMetadata,
    Scenario,
    ScenarioPurpose,
    ScenarioRun,
    SearchConfig,
    UnavailablePurpose,
)
from app.tste.domain.search import (
    EXTENDED_VECTORS,
    VECTORS,
    BoundedDfsSearch,
    Option,
    ScenarioSearch,
    SearchProblem,
    constrain_options,
    derive_options,
    person_locations,
)
from app.tste.domain.snapshot import snapshot_hash

GENERATED_PURPOSES = (
    ScenarioPurpose.DELIVERY,
    ScenarioPurpose.BALANCED,
    ScenarioPurpose.GROWTH,
)


def _failure(code: ReasonCode, detail: str, blocking: tuple[str, ...] = ()) -> GenerationFailure:
    return GenerationFailure(
        reason_code=code,
        detail=detail,
        blocking_role_ids=blocking,
        safe_alternatives=REASON_CATALOG[code].safe_alternatives,
    )


def _composition(proposal: TeamProposal) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((a.role_id, a.person_id) for a in proposal.assignments))


def _scenario_id(composition: tuple[tuple[str, str], ...]) -> str:
    digest = hashlib.sha256("|".join(f"{r}={p}" for r, p in composition).encode()).hexdigest()
    return f"S-{digest[:8].upper()}"


def _unavailable_growth(dataset: TsteDataset, wishes: int) -> UnavailablePurpose:
    if wishes == 0:
        code = ReasonCode.NO_CONSENTED_PREFERENCE
        detail = "Stretch 希望を公開している人がいないため、希望を使わない中立案のみ作成しました"
    elif not any(r.allows_stretch for r in dataset.roles):
        code = ReasonCode.INFEASIBLE_HARD_CONSTRAINT
        detail = "Stretch を許可している Role がありません"
    else:
        code = ReasonCode.MENTOR_UNAVAILABLE
        detail = "適格で利用可能な支援者を確保できる Stretch の組合せがありません"
    return UnavailablePurpose(
        purpose=ScenarioPurpose.GROWTH,
        reason_code=code,
        detail=detail,
        safe_alternatives=REASON_CATALOG[code].safe_alternatives,
    )


def _criteria_note(config: SearchConfig) -> str:
    if (
        config.pins
        or config.exclusions
        or config.policy.verified_only
        or config.policy.max_peak_utilization is not None
    ):
        return "。固定・除外・必須基準の設定も候補を絞っています"
    return ""


def _with_fixed_team(config: SearchConfig, team: TeamProposal | None) -> SearchConfig:
    """Turn keep_team_fixed into pins on today's assignments."""
    if not config.keep_team_fixed:
        return config
    if team is None:
        raise ValueError("keep_team_fixed requires a current team")
    own = {a.role_id: a.person_id for a in team.assignments}
    for pin in config.pins:
        if own.get(pin.role_id) != pin.person_id:
            raise ValueError(f"pin conflicts with keep_team_fixed: {pin.role_id}")
    pinned = {pin.role_id for pin in config.pins}
    extra = tuple(Pin(role_id=r, person_id=p) for r, p in sorted(own.items()) if r not in pinned)
    return config.model_copy(update={"pins": (*config.pins, *extra)})


def _validate_config(dataset: TsteDataset, config: SearchConfig) -> None:
    roles = {r.role_id for r in dataset.roles}
    people = {p.person_id for p in dataset.persons}
    for pin in config.pins:
        if pin.role_id not in roles or pin.person_id not in people:
            raise ValueError(f"unknown role or person in pin: {pin.role_id}/{pin.person_id}")
    if len({pin.role_id for pin in config.pins}) != len(config.pins):
        raise ValueError("a role can be pinned to only one person")
    for exclusion in config.exclusions:
        if exclusion.person_id not in people or (
            exclusion.role_id is not None and exclusion.role_id not in roles
        ):
            raise ValueError(f"unknown role or person in exclusion: {exclusion.person_id}")


def generate_scenarios(
    dataset: TsteDataset,
    as_of: date,
    config: SearchConfig | None = None,
    *,
    search: ScenarioSearch | None = None,
    clock: Callable[[], float] = time.monotonic,
    current_team: TeamProposal | None = None,
    realign: bool = False,
    extended: bool = False,
) -> ScenarioRun:
    config = config or SearchConfig()
    started = clock()
    snapshot = snapshot_hash(dataset, as_of, config)
    config = _with_fixed_team(config, current_team)

    def metadata(nodes: int, teams: int, exhausted: bool, timed_out: bool) -> RunMetadata:
        return RunMetadata(
            snapshot_hash=snapshot,
            rules_version=RULES_VERSION,
            search_version=SEARCH_VERSION,
            seed=config.seed,
            as_of=as_of,
            node_budget=config.node_budget,
            nodes_examined=nodes,
            candidate_teams_examined=teams,
            exhausted=exhausted,
            timed_out=timed_out,
            elapsed_ms=int((clock() - started) * 1000),
        )

    improvement = (
        improve_work_context(dataset, current_team, as_of) if current_team is not None else None
    )
    _validate_config(dataset, config)
    options, pinned = constrain_options(derive_options(dataset, as_of), config)
    blocking = tuple(
        r.role_id
        for r in dataset.roles
        if (r.is_critical or r.role_id in pinned) and not options[r.role_id]
    )
    if blocking:
        return ScenarioRun(
            metadata=metadata(0, 0, True, False),
            scenarios=(),
            failure=_failure(
                ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                "必須 Role に、必須条件（稼働・期間・水準・利用許可）を満たす候補がいません"
                + _criteria_note(config),
                blocking,
            ),
            operating_improvement=improvement,
        )

    problem = SearchProblem(dataset, as_of, options, person_locations(dataset), pinned)
    outcome = (search or BoundedDfsSearch()).search(problem, config, clock)

    candidates: dict[tuple[tuple[str, str], ...], tuple[Assembled, ObjectiveMetrics]] = {}

    def collect(
        teams: list[tuple[Option, ...]],
        into: dict[tuple[tuple[str, str], ...], tuple[Assembled, ObjectiveMetrics]],
    ) -> None:
        for team in teams:
            proposal = TeamProposal(
                assignments=tuple(
                    Assignment(role_id=o.role_id, person_id=o.person_id, is_stretch=o.is_stretch)
                    for o in team
                )
            )
            key = _composition(proposal)
            if key in candidates or key in into:
                continue
            assembled = assemble(dataset, proposal, as_of)
            if assembled.evaluation.failures:
                continue
            into[key] = (
                assembled,
                compute_metrics(
                    assembled.dataset,
                    proposal,
                    assembled.dataset.support_requests,
                    assembled.evaluation,
                    as_of,
                ),
            )

    collect(outcome.teams, candidates)

    # S4 and S5 also look in directions of their own (ADR-025). This runs only with the extension
    # on, only after the S1-S3 search, with its own node budget and in the time left. What it
    # finds never enters the S1-S3 front, so S1-S3 stay exactly as before.
    more: dict[tuple[tuple[str, str], ...], tuple[Assembled, ObjectiveMetrics]] = {}
    nodes, exhausted, timed_out = outcome.nodes_examined, outcome.exhausted, outcome.timed_out
    left = config.time_limit_seconds - (clock() - started)
    if extended and search is None and candidates and not timed_out and left > 0:
        budget = max(100, config.node_budget * len(EXTENDED_VECTORS) // len(VECTORS))
        wider = BoundedDfsSearch(EXTENDED_VECTORS).search(
            problem,
            config.model_copy(update={"node_budget": budget, "time_limit_seconds": left}),
            clock,
        )
        collect(wider.teams, more)
        nodes += wider.nodes_examined
        exhausted = exhausted and wider.exhausted
        timed_out = timed_out or wider.timed_out

    meta = metadata(nodes, len(candidates) + len(more), exhausted, timed_out)
    if not candidates:
        code = (
            ReasonCode.SOLVER_TIMEOUT
            if outcome.timed_out
            else ReasonCode.INFEASIBLE_HARD_CONSTRAINT
        )
        detail = (
            "探索が時間内に完了せず、候補を得られませんでした"
            if outcome.timed_out
            else "各 Role の候補はいますが、稼働・支援・権限の組合せで成立するチームがありません"
            + _criteria_note(config)
        )
        return ScenarioRun(
            metadata=meta,
            scenarios=(),
            failure=_failure(code, detail),
            operating_improvement=improvement,
        )

    entries = sorted(candidates.items(), key=lambda item: item[0])
    front = pareto_front(entries, lambda item: item[1][1])
    wishes = entries[0][1][1].disclosed_stretch_wishes

    picked: dict[tuple[tuple[str, str], ...], list[ScenarioPurpose]] = {}
    unavailable: list[UnavailablePurpose] = []
    for purpose in GENERATED_PURPOSES:
        pool = front
        if purpose is ScenarioPurpose.GROWTH:
            pool = [item for item in front if item[1][1].stretch_roles > 0]
            if not pool:
                unavailable.append(_unavailable_growth(dataset, wishes))
                continue
        best = min(pool, key=lambda item: (purpose_preference(purpose, item[1][1]), item[0]))
        picked.setdefault(best[0], []).append(purpose)

    extra = None
    if extended:
        backup_options, _ = constrain_options(
            derive_options(dataset, as_of), config.model_copy(update={"pins": ()})
        )
        everything = sorted([*candidates.items(), *more.items()], key=lambda item: item[0])
        extra = pick_extended(everything, dataset, as_of, backup_options)
        for key, added in extra.purposes.items():
            picked.setdefault(key, []).extend(added)
        unavailable.extend(extra.unavailable)
        candidates.update(more)
    on_front = {key for key, _ in front}

    def cut_short(key: tuple[tuple[str, str], ...]) -> bool:
        return outcome.timed_out or (key in more and timed_out)

    scenario_ids = {key: _scenario_id(key) for key in picked}
    compared = [(scenario_ids[key], candidates[key][1]) for key in picked]
    scenarios: list[Scenario] = []
    for key, purposes in picked.items():
        assembled, metrics = candidates[key]
        others = [(scenario_ids[other], candidates[other][1]) for other in picked if other != key]
        explanation = build_explanation(
            tuple(purposes),
            metrics,
            assembled.evaluation,
            assembled.support_plan,
            assembled.dataset,
            as_of,
            cut_short(key),
            others,
        )
        proposal = assembled.proposal
        if extra is not None and key in extra.backups:
            proposal = proposal.model_copy(update={"backups": extra.backups[key]})
            explanation = explanation.model_copy(
                update={
                    "uncertainties": (
                        *explanation.uncertainties,
                        "副担当の合意が未取得（平常時の稼働には数えません）",
                    )
                }
            )
        if key not in on_front:
            explanation = explanation.model_copy(
                update={
                    "tradeoffs": (
                        *explanation.tradeoffs,
                        "S1〜S3 を比べた候補の外から選んだ案です。"
                        "他の案より劣る指標があれば、そのまま並べて示します",
                    )
                }
            )
        scenarios.append(
            Scenario(
                scenario_id=scenario_ids[key],
                purposes=tuple(purposes),
                proposal=proposal,
                support_plan=assembled.support_plan,
                evaluation=assembled.evaluation,
                metrics=metrics,
                explanation=explanation,
                provisional=cut_short(key),
                opportunity=extra.opportunity.get(key) if extra else None,
                resilience=extra.resilience.get(key) if extra else None,
            )
        )
    if realign:
        aligned = build_realign(dataset, current_team, improvement, as_of, config, compared)
        if isinstance(aligned, Scenario):
            scenarios.append(aligned)
        else:
            unavailable.append(aligned)
    return ScenarioRun(
        metadata=meta,
        scenarios=tuple(scenarios),
        unavailable_purposes=tuple(unavailable),
        operating_improvement=improvement,
    )
