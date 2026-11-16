# Network Compass — Repository Instructions

Network Compass is a **person-first internal networking platform**. The repository documentation under `docs/` is the system of record. This file is intentionally short: use it as a map, then read the relevant specification before editing code.

## Before any implementation

1. Read `docs/index.md`.
2. Read the issue file under `docs/issues/`.
3. Read every specification referenced by that issue.
4. Read accepted ADRs that affect the touched area.
5. Inspect existing code before proposing changes.
6. Produce a concise implementation plan before coding.
7. If the issue conflicts with an accepted spec or ADR, stop and report the conflict instead of silently changing the design.

## ⚠️ スケーリング制約（新規リポジトリメソッドを追加する前に確認）

現在の `SqlAlchemyFactRepository` は **全行ロードパターン** で実装されており、
社員 〜500人まで快適に動作するが、それ以上では線形にレイテンシが増大する。

**新しいリポジトリメソッドを追加するときは必ず自問すること：**

> 「このメソッドは全行 SELECT しているか？」
> → YES の場合、`WHERE` / `LIMIT` を SQL 側に入れることを検討する。

スケールアップのトリガーと対応手順は **`docs/architecture/scaling.md`** に記載。
全社展開（数万人規模）が決定したタイミングで参照し、Phase 1〜3 を実施すること。

## Product invariants

- The default graph is **Person ↔ Person**. Organization, Community, Activity, Skill, and Project are context.
- The product helps people **remember, reconnect, discover, meet, and introduce**; the relationship graph is never used for employee ranking, monitoring, staffing decisions, or sales-CRM purposes.
- **Team Design module (TSTE, ADR-011)** is an isolated bounded context (`app/tste/`) that supports human decisions on team composition. It never reads relationship data, never produces an overall person score, and never writes to staffing/HR systems. See HC-T1~T7.
- Do not rank people by centrality, relationship count, network score, influence, or seniority.
- Missing data is not evidence of a weak relationship.
- New joiners include both **graduate hires and experienced hires**; Network Ramp must not assume one group only.
- Recommendations and relationship state are deterministic/explainable in v0.1. Do not add opaque ML ranking.

## Privacy invariants

- A user's individual relationship graph is visible to that user, not to administrators.
- Enforce visibility server-side; do not rely on frontend hiding.
- Never ingest or expose Teams message bodies, email bodies, transcripts, private audio, GPS, or Bluetooth proximity.
- Activities/interests are used only when explicitly user-declared and visibility permits.
- **HC-R1 (関係性採点拒否)**: relationship_strength is private to the focal user. Never expose it in admin, manager, or HR views, or include it in any evaluation/staffing data export.
- **HC-R2 (個人不利益予測拒否)**: do not derive or surface predictions of negative individual outcomes (attrition risk, disengagement score, underperformance likelihood) from graph data.
- **HC-R3 (評価遮断)**: interaction records captured in Network Compass must not flow to HR evaluation, performance review, or employment-decision pipelines.
- **HC-R4 (個人/組織境界)**: do not aggregate individual relationship graphs into org-level signals or expose them to managers as a monitoring tool.

TSTE hard constraints (details: `docs/product/product-principles.md`, `docs/product/tste-requirements-v1.md`):

- **HC-T1 (総合人物スコア禁止)**: no `overall_person_score`, personality/aptitude score, success probability, or cross-person ranking. Show per-role evidence coverage, gaps, and per-scenario objective metrics side by side.
- **HC-T2 (関係データ遮断)**: code under `app/tste/` must not import or read RelationshipProfile / relationship_strength / InteractionEvent / NetworkHealth / Recommendation / graph projection. Expert/Mentor candidates come only from person-declared `SupportOffer` records. Enforced by an architecture test.
- **HC-T3 (保護属性・推定禁止)**: no age, gender, nationality, ethnicity, health/family, private consultation notes, or personality/emotion inference from chat/call/activity logs in schema, API, ETL, or prompts.
- **HC-T4 (Hard制約は相殺しない)**: unknown/unverified evidence is neither "qualified" nor "unqualified" — it is pending confirmation. A hard-constraint violation is never offset by a high score.
- **HC-T5 (人間決裁・Shadow Mode)**: no write path to staffing/HR systems and no "confirm placement" action. AI outputs are proposals; Override reasons are stored.
- **HC-T6 (同意と公開範囲)**: Will/Career/Stretch/work-style data is used only if the person disclosed it for that purpose; non-disclosure is never penalized. Expert/Mentor support counts only after acceptance.
- **HC-T7 (再現性・監査)**: each scenario run stores input snapshot, rule/solver version, and seed; runs, views, overrides, and decisions are audit-logged.
- MVP0 uses 100% synthetic data. No real person data until HR/Privacy/Legal/Security/data-owner approval (ADR-011).

## AI design principles

All AI-assisted features, recommendations, and insights must follow the four principles in `docs/product/ai-design-principles.md`:
1. AI presents options; humans decide. No irreversible auto-action.
2. Do not evaluate or predict individuals (HC-R1~R4 above).
3. Show uncertainty honestly; every recommendation must include evidence.
4. Present reversible actions in weight order: 軽い → 中 → 重.

## Approved v0.1 stack

- Frontend: Next.js, React, TypeScript, Sigma.js, Graphology, TanStack Query
- Backend: FastAPI, Python, Pydantic, SQLAlchemy 2.x
- Data: PostgreSQL, Alembic
- Graph computation: NetworkX
- Tests: Vitest, React Testing Library, pytest, Playwright
- Local: Docker Compose
- API contract: FastAPI OpenAPI

Do **not** add Neo4j, Redis, Kafka/RabbitMQ, Kubernetes, GraphQL, vector databases, agent frameworks, or split microservices without an approved ADR.
TSTE scenario search is deterministic pure Python; OR-Tools/CP-SAT is not approved (ADR-012). LLM-generated explanations are not approved for TSTE.

## Layering

Backend: `api -> application -> domain -> infrastructure`.

Business logic must not live in React components or FastAPI routers. Relationship calculation, recommendation ranking, network-ramp phase determination, graph candidate ranking, and network-health calculation belong in backend domain/application services.

## Source-of-truth model

Fact/source data -> derived models -> UI read models.

`InteractionEvent` and other facts are the source. `RelationshipProfile`, `Recommendation`, and `NetworkHealthProfile` are recalculable derived data. Never make synthetic `RelationshipState` the source of truth.

## Graph UX invariants

- Preserve the user's mental map; do not globally re-layout after every click.
- Initial projection: 1 focal user, <=24 primary 1-hop people, <=12 2-hop teaser people.
- Expand: <=8 new nodes per action.
- Soft visible limit: 60; hard visible limit: 80.
- Node size = current relevance, never career level.
- Edge width = relationship strength; edge opacity = current activation.
- Dormant = dashed/lower opacity; potential/2-hop = dotted or muted.
- Detailed content belongs in the Person Detail drawer, not on the canvas.

## Quality gate

A task is complete only when acceptance criteria are satisfied, tests/lint/typecheck pass, API/specs are updated when needed, privacy and architecture boundaries are preserved, and no unrelated future scope is added.

## Key navigation

- Product: `docs/product/index.md`
- Domain: `docs/domain/index.md`
- UX: `docs/ux/index.md`
- Architecture/ADRs: `docs/architecture/index.md`
- Synthetic data: `docs/data/synthetic-data-spec.md`
- Testing: `docs/testing/index.md`
- Issues: `docs/issues/index.md`
- Codex workflow: `docs/codex/index.md`
- NC-012 through NC-020 are complete. Next task: refer to `docs/issues/index.md` for
  the next issue to implement. NC-020 (Playwright E2E coverage for VS003) was completed on 2026-08-10.
