import { cleanup, fireEvent, screen, within } from "@testing-library/react";

import {
  CANDIDATE_LABEL,
  CapacityView,
  STATE_LABEL,
} from "../features/tste/capacity-view";
import type { CapacityPlan } from "../lib/api/tste";
import {
  cloneDecisionRun,
  mockFetch,
  renderWithClient,
  setRole,
} from "./tste-helpers";

const search = vi.hoisted(() => ({ value: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/capacity",
  useSearchParams: () => search.value,
}));

const run = cloneDecisionRun();
const RUN = `/api/tste/scenarios/${run.runId}`;
const FIRST = run.run.scenarios[0]!.scenarioId;
const SECOND = run.run.scenarios[1]!.scenarioId;

function plan(
  scenarioId: string,
  extra: Partial<CapacityPlan> = {},
): CapacityPlan {
  return {
    candidates: [
      {
        kinds: ["shift_timing", "split_review", "accepted_support"],
        roleIds: ["role-ai-design", "role-qa"],
        weekStart: "2026-11-23",
      },
    ],
    peakWeeks: 1,
    roles: [
      {
        allocatedHoursPerWeek: 20,
        demandHoursPerWeek: 20,
        period: { end: "2027-01-31", start: "2026-11-16" },
        roleId: "role-ai-design",
        roleTitle: "AI設計",
        supportConfirmedHours: 0,
        supportPendingHours: 2,
      },
      {
        allocatedHoursPerWeek: null,
        demandHoursPerWeek: 10,
        period: { end: "2027-01-31", start: "2026-11-16" },
        roleId: "role-qa",
        roleTitle: "品質保証",
        supportConfirmedHours: 1.5,
        supportPendingHours: 0,
      },
    ],
    scenarioId,
    unknownWeeks: 1,
    weeks: [
      {
        demandHours: 30,
        permittedHours: 40,
        state: "within",
        unassignedRoles: 0,
        unmeasuredPeople: 0,
        weekEnd: "2026-11-22",
        weekStart: "2026-11-16",
      },
      {
        demandHours: 30,
        permittedHours: 24.5,
        state: "peak",
        unassignedRoles: 1,
        unmeasuredPeople: 0,
        weekEnd: "2026-11-29",
        weekStart: "2026-11-23",
      },
      {
        demandHours: 30,
        permittedHours: 20,
        state: "unknown",
        unassignedRoles: 0,
        unmeasuredPeople: 1,
        weekEnd: "2026-12-06",
        weekStart: "2026-11-30",
      },
    ],
    ...extra,
  };
}

function capacityRoute(extra: Partial<CapacityPlan> = {}) {
  return () => plan(FIRST, extra);
}

async function open(
  query = `run=${run.runId}&scenario=${FIRST}`,
  extra: Record<string, unknown> = {},
  role: Parameters<typeof setRole>[0] = "pl",
) {
  search.value = new URLSearchParams(query);
  setRole(role);
  const fetchMock = mockFetch({
    "/api/people/me": new Response("{}", { status: 404 }),
    [RUN]: run,
    [`${RUN}/capacity`]: capacityRoute(),
    ...extra,
  });
  renderWithClient(<CapacityView />);
  return fetchMock;
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  search.value = new URLSearchParams();
});

describe("CapacityView — which run and who", () => {
  it("asks for a scenario when no run is given, and asks the server nothing", async () => {
    const fetchMock = await open("");
    const card = (await screen.findByText(/見たい案を選んでください/)).closest(
      "section",
    )!;
    expect(within(card).getByRole("link")).toHaveAttribute(
      "href",
      "/tste/scenarios",
    );
    expect(asked(fetchMock).some((u) => u.includes("/capacity"))).toBe(false);
  });

  it.each(["member", "tno_hr", "admin"] as const)(
    "is not offered to %s and asks for nothing",
    async (role) => {
      const fetchMock = await open(undefined, {}, role);
      expect(await screen.findByRole("note")).toHaveTextContent(
        "「稼働の見通し」は、いまのロール",
      );
      expect(
        asked(fetchMock).some((u) => u.includes("/api/tste/scenarios")),
      ).toBe(false);
    },
  );

  it("asks for the chosen scenario, and another when it is switched", async () => {
    const fetchMock = await open();
    await screen.findAllByTestId("tste-cap-week");
    expect(asked(fetchMock)).toContain(`${RUN}/capacity?scenarioId=${FIRST}`);
    fireEvent.change(screen.getByLabelText("案"), {
      target: { value: SECOND },
    });
    await screen.findAllByTestId("tste-cap-week");
    expect(asked(fetchMock)).toContain(`${RUN}/capacity?scenarioId=${SECOND}`);
  });
});

describe("CapacityView — the scenario in the address", () => {
  it("opens the scenario named in the address, not the first one", async () => {
    const fetchMock = await open(`run=${run.runId}&scenario=${SECOND}`);
    await screen.findAllByTestId("tste-cap-week");
    expect(asked(fetchMock)).toContain(`${RUN}/capacity?scenarioId=${SECOND}`);
    expect(asked(fetchMock)).not.toContain(
      `${RUN}/capacity?scenarioId=${FIRST}`,
    );
  });
});

describe("CapacityView — what is shown", () => {
  it("lists each week with demand, permitted hours, unmeasured people and its state", async () => {
    await open();
    const rows = await screen.findAllByTestId("tste-cap-week");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toHaveTextContent("2026-11-16〜2026-11-22");
    expect(rows[0]).toHaveTextContent(STATE_LABEL.within);
    expect(rows[1]).toHaveTextContent("24.5 時間");
    expect(rows[1]).toHaveTextContent(STATE_LABEL.peak);
    expect(rows[2]).toHaveTextContent("1 人");
    expect(rows[2]).toHaveTextContent(STATE_LABEL.unknown);
    expect(screen.getByTestId("tste-cap-summary")).toHaveTextContent(
      "ピークの週 1・判断できない週 1（全 3 週）",
    );
  });

  it("shows each role's hours, an unassigned role as such, and support kept apart", async () => {
    await open();
    const rows = await screen.findAllByTestId("tste-cap-role");
    expect(rows[0]).toHaveTextContent("AI設計");
    expect(rows[1]).toHaveTextContent("担当なし");
    expect(rows[1]).toHaveTextContent("1.5 時間");
  });

  it("offers the fixed candidates for a peak week by role name, with a link to record the decision", async () => {
    await open();
    const [candidate] = await screen.findAllByTestId("tste-cap-candidate");
    expect(candidate).toHaveTextContent("2026-11-23 の週: AI設計・品質保証");
    for (const label of Object.values(CANDIDATE_LABEL)) {
      expect(candidate).toHaveTextContent(label);
    }
    expect(screen.getByRole("link", { name: "Decision Log" })).toHaveAttribute(
      "href",
      `/tste/decisions?run=${run.runId}&scenario=${FIRST}`,
    );
  });

  it("says there is no peak, and what to do about unknown weeks", async () => {
    await open(undefined, {
      [`${RUN}/capacity`]: capacityRoute({ candidates: [], peakWeeks: 0 }),
    });
    expect(
      await screen.findByTestId("tste-cap-no-candidates"),
    ).toHaveTextContent("許可された時間を確かめてから");
  });

  it("shows no percentage, person, rank, leave or 'optimal'", async () => {
    await open();
    await screen.findAllByTestId("tste-cap-week");
    const text = document.body.textContent ?? "";
    for (const word of [
      "%",
      "稼働率（",
      "高負荷",
      "休暇予定",
      "最適",
      "推奨",
      "AI アサイン",
    ]) {
      expect(text).not.toContain(word);
    }
    for (const p of run.people) {
      expect(text).not.toContain(p.pseudonym);
    }
  });

  it("explains an error without server detail", async () => {
    await open(undefined, {
      [`${RUN}/capacity`]: new Response(
        JSON.stringify({ error: { code: "X", message: "secret" } }),
        { status: 500 },
      ),
    });
    const alert = await screen.findByRole("alert");
    expect(alert).not.toHaveTextContent("secret");
    expect(within(alert).queryByRole("link")).toBeNull();
  });
});
