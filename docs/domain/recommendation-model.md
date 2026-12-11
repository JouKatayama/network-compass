# Recommendation Model v0.1

## Deterministic first

v0.1 ranking is rule-based and explainable. Do not use an LLM or opaque ML for ranking.

## Recommendation categories

RECONNECT, DISCOVER, KEEP_IN_TOUCH, RAMP, WELCOME, INTRODUCE.

## Reason-code priority

1. STRONG_PAST_RELATIONSHIP
2. BECOMING_DORMANT
3. COMMON_ACTIVITY
4. COMMON_COMMUNITY
5. MUTUAL_CONNECTION
6. ORG_PROXIMITY
7. RECENT_PERSON_CHANGE
8. SKILL_COMMONALITY
9. PROFESSIONAL_RELEVANCE

Social/activity reasons only use user-declared visible data.

## Reconnect

Conceptually favors high historical depth, low current activation, relevant timing/context, and confidence. Default recommendation cooldown is about 28 days, with different suppression for `later`, `not now`, and explicit reduce-similar feedback.

## Discover

Requires no direct meaningful relationship. Uses commonality, accessibility, contextual relevance, networking preference, and 2-hop introduction paths. Introduction through a mutual connection should be preferred over cold outreach when appropriate.

## Networking preferences

Continuous axes: explorationPreference, depthPreference, interactionStyle, workSocialBalance. Initial onboarding values may adapt from user feedback/behavior but user adjustment has priority.

## New Joiner Ramp

Graduate and experienced hires share the same foundation but use different initial priors. Graduate ranking emphasizes accessibility/role-model fit; experienced ranking can raise professional/context fit and network-gap fill earlier. Hire type never permanently determines behavior.

## Known / Unknown framing

Each recommendation presented to the user must include at least one piece of verifiable evidence (わかっていること):
- RECONNECT: prior interaction count, last contact date, shared project history.
- DISCOVER: shared community, shared skill, common 2-hop connection.
- INVESTMENT: matching skill names, low current activation despite some historical depth.

Where confidence is incomplete (e.g., DISCOVER with only one weak signal), the UI must not present the suggestion as a certainty. Acceptable: "まだ接点はありませんが、共通点があります。" Prohibited: "つながる価値があります" without evidence.

Reason codes serve as the machine-readable evidence basis. The UI must map at least one reason code to a human-readable evidence statement on every card.

## Effect × Confidence sorting

> **Superseded in part (2026-12-11):** [ADR-020](../architecture/adr/ADR-020-recommendation-order-and-wording.md) was adopted provisionally and implemented. The API no longer sorts across categories (the blended list is grouped RECONNECT, then DISCOVER), the Effect × Confidence table below is gone from the code, INVESTMENT is a fixed weekly shuffle with factual text, and DISCOVER no longer counts mutual connections. The text below describes the earlier design.


When ranking candidates across categories, use a two-axis framework:

- **Effect** = estimated change in relationship activation if the user takes action (proxy: historical_depth for RECONNECT; commonality score for DISCOVER).
- **Confidence** = quality and recency of evidence (proxy: data_confidence from relationship model; inherently higher for RECONNECT, lower for DISCOVER).

Sort priority:
1. High effect × high confidence → show first
2. High effect × low confidence → show with uncertainty disclosure
3. Low effect × high confidence → show later or omit
4. Low effect × low confidence → suppress unless no better option exists

RECONNECT candidates have inherently higher confidence (a prior relationship exists as evidence).
DISCOVER candidates have inherently lower confidence (no prior relationship, only contextual signals).
Within each category, engines already rank by their own score; this framework governs cross-category merging.

## Hard constraints for recommendations

- **HC-R1**: never surface relationship_strength as a user-facing score. Show relational language ("以前、深い関係でした") not numbers.
- **HC-R2**: do not derive or surface predictions of individual negative outcomes from low activation or dormancy.
- **HC-R3**: recommendation data and interaction capture must not flow to HR evaluation systems.
- Suppression cooldowns (28/60/90/180 days) are enforced server-side, not client-side.
