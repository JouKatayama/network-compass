# Architecture Decision Records

Accepted MVP decisions:

- ADR-001 PostgreSQL first; no Neo4j
- ADR-002 Sigma.js for graph rendering
- ADR-003 Modular monolith
- ADR-004 Rule-based recommendation first
- ADR-005 Interaction events as relationship evidence source
- ADR-006 Personal Graph Projection instead of full graph
- ADR-007 Desktop-first graph experience
- ADR-008 Dark-first semantic theme
- ADR-009 OpenAPI as API-contract source after implementation
- ADR-010 pnpm workspace + Python backend tooling split for monorepo

Accepted (2026-11-09):

- ADR-011 Team Design module (TSTE) as an isolated bounded context
- ADR-012 TSTE scenario search is deterministic pure-Python; OR-Tools deferred
- ADR-013 TSTE 6 scenarios (S4–S6), AssetRef and What-if extension — **Accepted**
- ADR-014 People Support as an isolated, confidential bounded context — **Accepted (design only; implementation gated on G1)**

Accepted (2026-11-17):

- ADR-015 TSTE Capability Graph — read-only projection of existing constraint results (CGSM) — **Accepted (Slices 1-4 implemented behind a flag; Slice 5, the member's own opportunity map, waits for identity)**

Proposed (not yet approved):

- ADR-016 TSTE verified identity (replace self-asserted role headers) — **Proposed; stage 0 (production closed) 2026-11-17, stages 1-2 (fake IdP only) 2026-11-18, stage 3 web side only (cookie to bearer, origin check, logout; no login or session issuing yet)**
- ADR-017 Team Context Intelligence (TCI) as a separate bounded context — **Proposed; Slices 1-2 implemented behind a flag (2026-11-27 and 2026-11-28); not an approval of the ADR; Slice 3 waits for identity**
- ADR-018 Decision Flow Intelligence (DFI) as a separate bounded context — **Proposed; S0-S4 implemented behind flags (S0 2026-11-17, S1-S4 2026-11-18); not an approval of the ADR**
- ADR-019 How to measure the effect of recommendations (IRA) without a personal behaviour log — **Proposed (2026-11-28); option B adopted provisionally by the user (HC-R4 exception for the PoV, consenting participants, aggregates only); the pure core, storage (3 tables) and an offline operator command are built, with no API or screen that reads it; not for real data until Privacy and the Network owner confirm**

- ADR-020 Order and wording of recommendations (no person rank or prospect; INVESTMENT order and text, cross-category sort, DISCOVER mutual connections) — **Proposed (2026-12-04); R-1 to R-5 adopted provisionally by the user on 2026-12-11 and implemented (R-5 needs a Privacy and Network check before real data); not an approval of the ADR**

- ADR-021 Storage decisions needed for Phase 2 (Decision Brief fields, task dependency/authority/deadline, source of truth for rules and delegation, personal-only data) — **Proposed (2026-12-14); S-1b, S-2b, S-3b and S-4b (Learning Journal) implemented on the owner's instruction (2026-12-14 to 2026-12-16); approval records by the deciders are not in the repository**

- ADR-022 Personal-only screens, one at a time (Growth Studio, Responsible Challenge Canvas, AI Output Review, Career Architecture; Re:Mind) — **Proposed (2026-12-15); P-1 (Growth Studio) implemented on the owner's instruction (2026-12-17); P-2 to P-4 not approved and not built; Claude is not the approver**

- ADR-023 Team-shared records, one kind at a time (Team Agreement, team work issues, Re:Align follow-up, rule change proposals and trial outcomes) — **Proposed (2026-12-22); nothing built; recommended place is a new `app/teamwork/` context using only a narrow TCI membership port; Claude is not the approver**

- ADR-024 Week review coordination (review cycles), support tied to time slots, and the person's own revocation of an acceptance (v10 M01–M03, M06–M08) — **Proposed (2026-12-28); the owner approved the recommended options on 2026-12-28 and they are implemented behind `NETWORK_COMPASS_TSTE_REVIEW_CYCLES` (off by default; the revoke endpoint is outside it); Q-7 (independent review) stays as built until the business confirms; Claude is not the approver**
- ADR-025 Keep S4 and S5 candidates from being lost to the S1–S3 narrowing (v10 M05; would partially supersede ADR-013) — **Proposed (2026-12-28); the owner approved option b on 2026-12-28 and it is implemented (search version tste-search-2; S1–S3 unchanged); Claude is not the approver**

Any conflicting architectural change requires a new ADR proposal.
