# Project Status

## Product/design status

| Area                         | Status           |
| ---------------------------- | ---------------- |
| Product definition           | Frozen v0.3      |
| MVP scope                    | Frozen v0.1      |
| User journeys                | Frozen v0.1      |
| Screen states                | Frozen v0.1      |
| Graph visualization          | Frozen v0.1      |
| Canonical data model         | Frozen v0.1      |
| API contract                 | Frozen v0.1      |
| Relationship model           | Frozen v0.1      |
| Recommendation model         | Frozen v0.1      |
| Network Health model         | Frozen v0.1      |
| New Joiner Network Ramp      | Frozen v0.1      |
| Synthetic data specification | Frozen v0.1      |
| System architecture          | Frozen v0.1      |
| ADR set                      | Accepted for MVP |
| Analog Interaction Capture   | Frozen v0.1      |

## Implementation status

**Completed:** NC-001 Repository Foundation — implemented, published, and accepted to proceed.

**Completed:** NC-002 Canonical Domain Models — human-reviewed, CI-verified, and merged.

**Completed:** NC-003 Synthetic Data Generator — human-reviewed, CI-verified, and merged.

**Completed:** NC-004 Relationship Engine v0.1 — human-reviewed and accepted at Review Gate A; user-correction semantics are deferred to a later frozen specification.

**Completed:** NC-005 Persistence + Demo Reset — human-reviewed, migration/reset verified, and accepted.

**Completed:** NC-006 Network Projection Service — human-reviewed and accepted at Review Gate B.

**Completed:** NC-007 API v0.1 — human-reviewed, CI-verified, and merged as PR #6.

**Completed:** NC-008 Frontend Shell + Graph Foundation — human-reviewed, CI-verified, and merged as
PR #7.

**Completed:** NC-009 Person Detail + Graph Interaction — accepted at Review Gate C, CI-verified,
and merged as PR #8.

**Completed:** NC-010 VS001 E2E + Hardening — all acceptance evidence was approved with a human GO
decision on 2026-08-09. VS001 is complete; PR #9 was CI-verified and merged.

**Completed:** NC-011 Analog Interaction Capture v0.1 — human-reviewed, CI-verified, and merged as
PR #10. VS002 accepted on 2026-08-10.

**Completed:** NC-012 Home Screen + Reconnect Recommendations v0.1 — human-reviewed, CI-verified,
and accepted on 2026-08-10. VS003 initial slice delivered.

**Completed:** NC-013 DISCOVER Recommendations v0.1 — DiscoverEngine implemented, Home screen
updated to 2-section layout (RECONNECT + DISCOVER), all quality gates passed on 2026-08-10.

**Completed:** NC-014 Home Feed: Network Updates + Insight v0.1 — GET /api/v1/me/home-feed
endpoint implemented; Home screen updated with "最近の動き" section and insight card;
all quality gates passed on 2026-08-10.

**Completed:** NC-015 New Joiner Network Ramp v0.1 — RampEngine (phase determination +
scoring), GET /api/v1/me/network-ramp, /ramp page, RAMP section on Home screen for
eligible users; 17 tests (12 domain + 5 API); all quality gates passed on 2026-08-10.

**Completed:** NC-016 Group Interaction Capture v0.1 — `CaptureInteractionCommand` extended
to `other_person_ids: tuple[UUID, ...]` (1–5); 1 event with N+1 participants, N profile
upserts per capture; backward-compat `otherPersonId` (singular) still accepted; capture
form updated with anchor pre-select + people search + checkbox multi-select (max 5);
3 new domain tests + 4 new API tests; all quality gates passed on 2026-08-10.

**VS003 Go/No-Go:** GO approved on 2026-08-10. NC-012〜NC-016（Home推薦・DISCOVER推薦・ホームフィード・Network Ramp・グループ記録）の全29受け入れ基準が PASS。全品質ゲート通過。残存リスク（Node.js v22 / Playwright E2E / グループ記録UIのUX改善余地）は次イシューへ繰り越し。本決定はプロダクション稼働承認を含まない。`docs/testing/vs003-acceptance-matrix.md` に証跡記録済み。

## Review gates

- Gate A after NC-004: Relationship Engine behavior/model review
- Gate B after NC-006: Network Projection JSON/product review
- Gate C after NC-009: Graph UX/human interaction review
- NC-010: Vertical Slice 001 Go/No-Go
- NC-011: Analog Interaction Capture pre-implementation specification freeze, then VS002 Go/No-Go
- NC-012: Home Screen + Reconnect Recommendations VS003 Go/No-Go
- VS003: NC-012〜NC-016 Go/No-Go — GO approved 2026-08-10
