# NC-012 — Home Screen + Reconnect Recommendations v0.1

**Status:** Active — building on VS001/VS002 foundation.

Implement the first Home screen slice: a minimal `GET /api/v1/me/recommendations` endpoint that
returns up to three deterministic RECONNECT recommendations, and a `/` Home page that surfaces them
as action-oriented cards.

Read and implement only the frozen versions of:

- `docs/product/mvp-scope.md` (Home is P0)
- `docs/domain/recommendation-model.md` (RECONNECT, reason-code priority, deterministic first)
- `docs/product/product-principles.md` (not a ranking/CRM product)
- `docs/architecture/api-contracts.md`
- `docs/architecture/privacy-security.md`

## Scope

- Rule-based RECONNECT recommendations only: dormant/weak relationships with meaningful historical
  depth, ranked by `historical_depth × (1 − current_activation) × data_confidence`.
- Up to 3 recommendations. If fewer than 3 qualify, show only what qualifies (never pad with weak
  suggestions).
- Person identity (display_name, role, org, avatar) is included in the API response so the Home
  screen needs no secondary fetch.
- Reason codes: `STRONG_PAST_RELATIONSHIP` (default) and `BECOMING_DORMANT` (high dormancy_ratio).
  Human-readable Japanese reason text included in the response.
- Home screen (`/`) replaces the current redirect. My Network (`/network`) is unchanged.
- AppRail gains a Home link; `aria-current="page"` tracks active route.

## Out of scope for this slice

- DISCOVER, KEEP_IN_TOUCH, RAMP, WELCOME, INTRODUCE categories.
- Recommendation cooldown / "later" / "not now" feedback.
- Networking preference axes.
- New Joiner Ramp content.
- Network health display.
- Any recommendation score or numeric breakdown shown to the user.
- Push notifications.

## Target areas

- `services/api/app/domain/recommendation.py` — `Recommendation` + `RecommendationReasonCode`
- `services/api/app/domain/recommendation_engine.py` — pure `RecommendationEngine`
- `services/api/app/application/recommendations.py` — `PersonalRecommendationQueryService`
- `services/api/app/models/recommendations.py` — Pydantic schemas
- `services/api/app/api/routes/recommendations.py` + `router.py`
- `packages/contracts/openapi.json` — regenerated artifact
- `apps/web/lib/api/recommendations.ts` + `apps/web/app/api/recommendations/route.ts`
- `apps/web/features/home/` — HomeScreen + RecommendationCard
- `apps/web/features/shared/app-rail.tsx` — extracted shared AppRail
- `apps/web/app/page.tsx` — render HomeScreen
- `apps/web/app/globals.css` — Home page styles
- `services/api/tests/domain/test_recommendation_engine.py`
- `services/api/tests/api/test_recommendations.py`
