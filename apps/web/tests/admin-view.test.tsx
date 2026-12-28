import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { cleanup, screen, waitFor, within } from "@testing-library/react";

import { GET as tsteFeatures } from "../app/api/tste/features/route";
import { AdminView } from "../features/admin/admin-view";
import { FEATURES, ROLES, fetchFeatureStates } from "../lib/api/admin";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/admin",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function world(extra: Record<string, unknown> = {}) {
  return mockFetch({
    "/api/dfi/features": { analytics: false, dfi: true },
    "/api/growth/features": { growth: false },
    "/api/journal/features": { journal: true },
    "/api/people/me": { displayName: "T", personId: "x" },
    "/api/tci/features": { tci: false },
    "/api/tste/features": { capabilityGraph: true, v3Scenarios: false },
    ...extra,
  });
}

const state = async (id: string) =>
  (await screen.findByTestId(`admin-feature-${id}`)).textContent ?? "";

describe("fetchFeatureStates", () => {
  it("reads each endpoint once and takes the right key from each", async () => {
    const fetchMock = world({
      "/api/tste/features": { capabilityGraph: false, v3Scenarios: true },
    });
    vi.stubGlobal("fetch", fetchMock);
    const s = await fetchFeatureStates();
    expect(s).toEqual({
      capabilityGraph: false,
      dfi: true,
      dfiAnalytics: false,
      growth: false,
      journal: true,
      tci: false,
      tsteExtended: true,
      tsteReviewCycles: false,
    });
    const urls = fetchMock.mock.calls.map(([u]) => String(u));
    expect(urls.filter((u) => u === "/api/tste/features")).toHaveLength(1);
    expect(urls.filter((u) => u === "/api/dfi/features")).toHaveLength(1);
  });

  it("counts a switch it cannot read as off", async () => {
    vi.stubGlobal(
      "fetch",
      world({
        "/api/dfi/features": new Response("{}", { status: 500 }),
        "/api/journal/features": () => {
          throw new Error("offline");
        },
        "/api/tste/features": { capabilityGraph: "yes", v3Scenarios: 1 },
      }),
    );
    const s = await fetchFeatureStates();
    expect(s.dfi).toBe(false);
    expect(s.journal).toBe(false);
    expect(s.capabilityGraph).toBe(false);
    expect(s.tsteExtended).toBe(false);
  });
});

describe("the TSTE features route", () => {
  it("reports S4 to S6 from its own switch", async () => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_V3_SCENARIOS", "on");
    vi.stubEnv("NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH", "");
    expect(await tsteFeatures().json()).toEqual({
      capabilityGraph: false,
      reviewCycles: false,
      v3Scenarios: true,
    });
    vi.stubEnv("NETWORK_COMPASS_TSTE_V3_SCENARIOS", "0");
    vi.stubEnv("NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH", " TRUE ");
    expect(await tsteFeatures().json()).toEqual({
      capabilityGraph: true,
      reviewCycles: false,
      v3Scenarios: false,
    });
  });

  it("reports the week's review coordination from its own switch (ADR-024)", async () => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "on");
    expect(await tsteFeatures().json()).toMatchObject({ reviewCycles: true });
    vi.stubEnv("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "");
    expect(await tsteFeatures().json()).toMatchObject({ reviewCycles: false });
  });
});

describe("AdminView", () => {
  it("shows each switch as read, with the setting that changes it", async () => {
    vi.stubGlobal("fetch", world());
    renderWithClient(<AdminView />);
    expect(await state("dfi")).toContain("有効");
    expect(await state("tci")).toContain("無効（既定）");
    expect(await state("capabilityGraph")).toContain("有効");
    expect(await state("tsteExtended")).toContain("無効（既定）");
    for (const f of FEATURES) expect(await state(f.id)).toContain(f.env);
  });

  it("always has S1 to S3, and S4 to S6 only where the setting is on", async () => {
    vi.stubGlobal("fetch", world());
    renderWithClient(<AdminView />);
    await waitFor(() =>
      expect(screen.getByTestId("admin-purpose-opportunity")).toHaveTextContent(
        "無効（既定",
      ),
    );
    expect(screen.getByTestId("admin-purpose-delivery")).toHaveTextContent(
      "S1 Delivery",
    );
    expect(screen.getByTestId("admin-purpose-growth")).toHaveTextContent(
      "いつも有効",
    );
    expect(screen.getByTestId("admin-purpose-realign")).toHaveTextContent(
      "S6 Re:Align",
    );
    cleanup();
    vi.stubGlobal(
      "fetch",
      world({ "/api/tste/features": { v3Scenarios: true } }),
    );
    renderWithClient(<AdminView />);
    await waitFor(() =>
      expect(screen.getByTestId("admin-purpose-resilience")).toHaveTextContent(
        "有効（S4〜S6",
      ),
    );
  });

  it("has nothing to switch, save or grant", async () => {
    vi.stubGlobal("fetch", world());
    renderWithClient(<AdminView />);
    await state("dfi");
    const main = within(screen.getByRole("main"));
    expect(main.queryAllByRole("checkbox")).toHaveLength(0);
    expect(main.queryAllByRole("switch")).toHaveLength(0);
    expect(main.queryAllByRole("button")).toHaveLength(0);
    expect(main.queryAllByRole("textbox")).toHaveLength(0);
  });

  it("lists roles without counting anyone, and every outside system as not connected", async () => {
    vi.stubGlobal("fetch", world());
    renderWithClient(<AdminView />);
    await state("dfi");
    const tste = screen.getByTestId("admin-roles-tste");
    expect(within(tste).getByText("tno_hr")).toBeInTheDocument();
    expect(screen.getByText(/人数は出しません/)).toBeInTheDocument();
    const page = document.querySelector(".tste-page")!.textContent ?? "";
    expect(page).not.toMatch(
      /\d+\s*人|%|％|キャリアパートナー|接続済み|連携中/,
    );
    const links = within(screen.getByTestId("admin-connections")).getAllByRole(
      "listitem",
    );
    expect(links.length).toBeGreaterThan(0);
    for (const li of links) expect(li).toHaveTextContent(/^未接続/);
    expect(
      within(screen.getByRole("main")).getByRole("link", {
        name: "監査と機能の状態",
      }),
    ).toHaveAttribute("href", "/governance");
  });
});

/** The role codes shown are the ones each context's permission table really has. */
describe("ROLES", () => {
  const enumValues = (context: string, cls: string): string[] => {
    const src = readFileSync(
      resolve(
        __dirname,
        `../../../services/api/app/${context}/domain/governance.py`,
      ),
      "utf-8",
    );
    const body = src.split(`class ${cls}(StrEnum):`)[1]!.split(/\n\S/)[0]!;
    return [...body.matchAll(/=\s*"([a-z_]+)"/g)].map((m) => m[1]!);
  };

  it.each([
    ["tste", "TsteRole"],
    ["dfi", "DfiRole"],
    ["tci", "TciRole"],
    ["journal", "JournalRole"],
    ["growth", "GrowthRole"],
  ])("matches the %s roles", (context, cls) => {
    const shown = ROLES.find((r) => r.id === context)!.roles.map((r) => r.role);
    expect([...shown].sort()).toEqual(enumValues(context, cls).sort());
  });
});
