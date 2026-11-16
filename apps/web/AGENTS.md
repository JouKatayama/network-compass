# Web App Instructions

Applies to `apps/web/**` in addition to root `AGENTS.md`.

- Keep product/business calculation out of React. Consume backend read models.
- Graph-specific logic belongs under the graph feature/subsystem rather than page components.
- Server state should use TanStack Query; local presentation state should remain local unless a demonstrated cross-feature need exists.
- Use semantic design tokens; do not scatter hard-coded colors.
- Preserve keyboard-accessible non-graph paths for critical selection/search actions.
- During NC-001, build only the application/test/tooling scaffold and a minimal foundation page. Do not implement `/network` product behavior ahead of NC-008.

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
