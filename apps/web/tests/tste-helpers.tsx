import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";

import auditFixture from "./fixtures/tste-audit.json";
import datasets from "./fixtures/tste-datasets.json";
import decisionsFixture from "./fixtures/tste-decisions.json";
import overviewFive from "./fixtures/tste-overview-five.json";
import editViolation from "./fixtures/tste-edit-violation.json";
import recomputeAbsent from "./fixtures/tste-recompute-absent.json";
import recomputeSettings from "./fixtures/tste-recompute-settings.json";
import runForDecisions from "./fixtures/tste-run-for-decisions.json";
import runFive from "./fixtures/tste-run-five.json";
import type {
  AuditEvent,
  DecisionView,
  ProjectOverview,
  RecomputeResult,
  StoredRun,
  TeamEditResult,
} from "../lib/api/tste";

export const DATASETS = datasets;
export const OVERVIEW = overviewFive as unknown as ProjectOverview;

export function cloneRecompute(kind: "absent" | "settings"): RecomputeResult {
  const source = kind === "absent" ? recomputeAbsent : recomputeSettings;
  return structuredClone(source) as unknown as RecomputeResult;
}

export function cloneEdit(): TeamEditResult {
  return structuredClone(editViolation) as unknown as TeamEditResult;
}

export function cloneDecisionRun(): StoredRun {
  return structuredClone(runForDecisions) as unknown as StoredRun;
}

export function cloneDecisions(): DecisionView[] {
  return structuredClone(
    decisionsFixture.decisions,
  ) as unknown as DecisionView[];
}

export function cloneAudit(): AuditEvent[] {
  return structuredClone(auditFixture.events) as unknown as AuditEvent[];
}

export function setRole(role: string, actor = ""): void {
  window.sessionStorage.setItem("tste-role", role);
  window.sessionStorage.setItem("tste-actor", actor);
}

export function cloneRun(): StoredRun {
  return structuredClone(runFive) as unknown as StoredRun;
}

type Handler = unknown | ((init?: RequestInit) => unknown);

export function mockFetch(routes: Record<string, Handler>) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const path = url.split("?")[0] ?? url;
    // "*suffix" keys match the end of the path and beat prefix keys; otherwise longest wins.
    const key = Object.keys(routes)
      .filter((k) =>
        k.startsWith("*") ? path.endsWith(k.slice(1)) : url.startsWith(k),
      )
      .sort(
        (a, b) =>
          Number(b.startsWith("*")) - Number(a.startsWith("*")) ||
          b.length - a.length,
      )[0];
    if (!key) return new Response("{}", { status: 404 });
    const handler = routes[key];
    const body =
      typeof handler === "function"
        ? (handler as (i?: RequestInit) => unknown)(init)
        : handler;
    if (body instanceof Response) return body;
    return new Response(JSON.stringify(body), {
      headers: { "content-type": "application/json" },
      status: 200,
    });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function renderWithClient(ui: ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { gcTime: 0, retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}

export function studioRoutes(run: StoredRun) {
  return {
    "/api/people/me": new Response("{}", { status: 404 }),
    "/api/tste/datasets/demo-five/overview": OVERVIEW,
    "/api/tste/datasets/demo-five/scenarios": run,
    "/api/tste/datasets/demo-extended/scenarios": run,
    "/api/tste/datasets": { datasets: DATASETS.datasets },
  };
}

/** The studio makes a run only when asked (v10 §6.1); tests ask the way a person does. */
export async function startExploring() {
  fireEvent.click(
    await screen.findByRole("button", { name: "シナリオを探索する" }),
  );
}
