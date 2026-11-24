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

- ADR-015 TSTE Capability Graph — read-only projection of existing constraint results (CGSM) — **Accepted (Slices 1-3 implemented behind a flag; later slices not started)**

Proposed (not yet approved):

- ADR-016 TSTE verified identity (replace self-asserted role headers) — **Proposed; stage 0 (production closed) 2026-11-17, stages 1-2 (fake IdP only) 2026-11-18, stage 3 web side only (cookie to bearer, origin check, logout; no login or session issuing yet)**
- ADR-017 Team Context Intelligence (TCI) as a separate bounded context — **Proposed; no code yet**
- ADR-018 Decision Flow Intelligence (DFI) as a separate bounded context — **Proposed; S0-S4 implemented behind flags (S0 2026-11-17, S1-S4 2026-11-18); not an approval of the ADR**

Any conflicting architectural change requires a new ADR proposal.
