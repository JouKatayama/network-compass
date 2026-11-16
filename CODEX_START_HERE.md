# Codex Start Here

Use this repository as a spec-driven implementation project. Do not infer future functionality from the product vision and implement it early.

## Active task

**NC-016 is complete** (Group Interaction Capture v0.1, completed 2026-08-10).
NC-012 through NC-016 are all done. Check `docs/issues/index.md` for the next issue.

Before any future implementation, read in order:

1. `AGENTS.md`
2. `PROJECT_STATUS.md`
3. `docs/issues/index.md` (find the next open issue)
4. `docs/product/mvp-scope.md` and relevant domain spec
5. ADR-003 (modular monolith) and `docs/architecture/api-contracts.md`
6. `services/api/AGENTS.md`
7. `apps/web/AGENTS.md`

## Required operating mode

Do not add KEEP_IN_TOUCH, RAMP, WELCOME, INTRODUCE, cooldown/feedback, or network-update
features unless they appear in an explicitly scoped, approved exec plan.

After implementation, report: commands run, acceptance criteria satisfied/not satisfied, files changed, and remaining risks/technical debt.

## Runtime baseline

Use stable/LTS versions compatible with the approved stack. The intended baseline for the initial scaffold is Node.js 24 LTS, pnpm 10.x, and Python 3.13.x. Do not upgrade major runtime families during NC-001 unless required by a dependency and explicitly documented.
