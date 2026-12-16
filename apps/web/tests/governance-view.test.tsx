import { cleanup, screen, waitFor, within } from "@testing-library/react";

import { GovernanceView } from "../features/governance/governance-view";
import { CONTEXTS, toRow } from "../lib/api/governance";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/governance",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const event = (actorId: string, action: string, detail: string | null) => ({
  action,
  actorId,
  actorRole: "member",
  detail,
  eventId: `e-${action}`,
  occurredAt: "2026-12-15T09:30:00Z",
  outcome: "allowed" as const,
  targetId: "SECRET-TARGET",
});

function world(extra: Record<string, unknown> = {}) {
  return mockFetch({
    "/api/dfi/features": { analytics: false, dfi: true },
    "/api/tci/features": { tci: false },
    "/api/journal/features": { journal: true },
    "/api/growth/features": { growth: true },
    "/api/tste/features": { capabilityGraph: false },
    "/api/tste/audit": { events: [event("pl-1", "run_scenarios", null)] },
    "/api/dfi/audit": { events: [event("pl-2", "view_request", "list")] },
    "/api/journal/audit": {
      events: [event("member-a", "write_own", "journal_created")],
    },
    "/api/growth/audit": {
      events: [event("member-b", "view_own", "growth_view")],
    },
    "/api/people/me": { displayName: "T", personId: "x" },
    ...extra,
  });
}

const sent = (fetchMock: ReturnType<typeof world>, tail: string) =>
  fetchMock.mock.calls.find(([url]) =>
    String(url).split("?")[0].endsWith(tail),
  );

describe("toRow", () => {
  it("drops who it was for a personal record and keeps it for a team context", () => {
    const raw = event("member-a", "write_own", "journal_created");
    const byId = Object.fromEntries(CONTEXTS.map((c) => [c.id, c]));
    expect(toRow(byId.journal, raw).actor).toBeNull();
    expect(toRow(byId.growth, raw).actor).toBeNull();
    expect(toRow(byId.tci, raw).actor).toBeNull();
    expect(toRow(byId.dfi, raw).actor).toBe("member-a");
    expect(toRow(byId.tste, raw)).not.toHaveProperty("targetId");
  });
});

describe("Governance & Audit (UI-35)", () => {
  it("has as many cells in each row as there are column headings", async () => {
    world();
    renderWithClient(<GovernanceView />);
    for (const id of ["dfi", "journal"]) {
      const section = await screen.findByTestId(`governance-${id}`);
      const table = await within(section).findByRole("table");
      const headings = within(table).getAllByRole("columnheader").length;
      for (const row of within(table).getAllByRole("row").slice(1)) {
        expect(within(row).getAllByRole("cell")).toHaveLength(headings);
      }
    }
  });

  it("shows each context's trail, and who it was only for the team contexts", async () => {
    world();
    renderWithClient(<GovernanceView />);
    const dfi = await screen.findByTestId("governance-dfi");
    await within(dfi).findByText("view_request");
    expect(dfi).toHaveTextContent("pl-2");
    const journal = screen.getByTestId("governance-journal");
    await within(journal).findByText("write_own");
    expect(journal).toHaveTextContent("journal_created");
    expect(journal).not.toHaveTextContent("member-a");
    expect(within(journal).queryByText("操作者")).toBeNull();
    const growth = screen.getByTestId("governance-growth");
    await within(growth).findByText("view_own");
    expect(growth).not.toHaveTextContent("member-b");
    expect(document.body).not.toHaveTextContent("SECRET-TARGET");
  });

  it("asks as an administrator, with a bounded limit", async () => {
    const fetchMock = world();
    renderWithClient(<GovernanceView />);
    await screen.findAllByText("view_request");
    const call = sent(fetchMock, "/api/dfi/audit");
    expect(String(call?.[0])).toContain("limit=50");
    expect(
      (call?.[1] as RequestInit).headers as Record<string, string>,
    ).toMatchObject({ "X-DFI-Role": "admin" });
  });

  it("does not ask for the trail of a feature that is off, and says it is off", async () => {
    const fetchMock = world();
    renderWithClient(<GovernanceView />);
    const tci = await screen.findByTestId("governance-tci");
    await within(tci).findByText("この環境では有効になっていません。");
    expect(sent(fetchMock, "/api/tci/audit")).toBeUndefined();
    await waitFor(() =>
      expect(screen.getByTestId("governance-feature-tci")).toHaveTextContent(
        "無効",
      ),
    );
    expect(screen.getByTestId("governance-feature-tste")).toHaveTextContent(
      "有効",
    );
  });

  it("says plainly when the role is not an administrator", async () => {
    world({
      "/api/dfi/audit": new Response(
        JSON.stringify({ error: { code: "DFI_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    renderWithClient(<GovernanceView />);
    const dfi = await screen.findByTestId("governance-dfi");
    expect(
      await within(dfi).findByText("管理者のロールでないため、読めません。"),
    ).toBeVisible();
  });

  it("has no switch, button or field that changes anything", async () => {
    world();
    renderWithClient(<GovernanceView />);
    await screen.findAllByText("view_request");
    const main = document.querySelector("main") as HTMLElement;
    expect(within(main).queryAllByRole("button")).toHaveLength(0);
    expect(within(main).queryAllByRole("checkbox")).toHaveLength(0);
    expect(within(main).queryAllByRole("switch")).toHaveLength(0);
    expect(within(main).queryAllByRole("textbox")).toHaveLength(0);
    expect(main.textContent).not.toMatch(/スコア|順位|ランキング|%|％/);
  });
});
