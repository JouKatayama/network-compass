import { describe, expect, it } from "vitest";

import {
  currentItem,
  isInArea,
  navGroups,
  type NavFeatures,
  type NavItem,
} from "../features/shared/nav-model";

const OFF: NavFeatures = { dfi: false, tci: false };
const ON: NavFeatures = { dfi: true, tci: true };

const hrefs = (features: NavFeatures) =>
  navGroups(features).flatMap((g) =>
    g.items.flatMap((i) => [i.href, ...(i.children ?? []).map((c) => c.href)]),
  );

describe("navGroups — which links exist", () => {
  it("keeps every page that was reachable from the old navigation", () => {
    expect(hrefs(OFF)).toEqual(
      expect.arrayContaining([
        "/",
        "/network",
        "/network/health",
        "/people",
        "/connect",
        "/scout",
        "/tste/scenarios",
        "/settings",
        "/settings/privacy",
        "/recommendations",
      ]),
    );
  });

  it("has no link for the Learning Journal unless it is on, and then one only", () => {
    expect(hrefs(OFF)).not.toContain("/growth/journal");
    expect(hrefs(ON)).not.toContain("/growth/journal");
    const on = hrefs({ ...OFF, journal: true });
    expect(on.filter((h) => h === "/growth/journal")).toHaveLength(1);
    expect(
      currentItem(navGroups({ ...OFF, journal: true }), "/growth/journal"),
    ).toBe("learningJournal");
  });

  it("has no link for Growth Studio unless it is on, and then one only", () => {
    expect(hrefs(OFF)).not.toContain("/growth");
    expect(hrefs(ON)).not.toContain("/growth");
    expect(
      hrefs({ ...OFF, growth: true }).filter((h) => h === "/growth"),
    ).toHaveLength(1);
    const both = navGroups({ ...OFF, growth: true, journal: true });
    expect(currentItem(both, "/growth")).toBe("growthStudio");
    // The longer prefix wins, so only one of the two links is current.
    expect(currentItem(both, "/growth/journal")).toBe("learningJournal");
  });

  it("lists the decision flow analysis only when its own switch is on", () => {
    expect(hrefs({ ...OFF, dfi: true })).not.toContain("/dfi/analytics");
    expect(hrefs({ ...OFF, dfi: true, dfiAnalytics: true })).toContain(
      "/dfi/analytics",
    );
    expect(hrefs({ ...OFF, dfiAnalytics: true })).not.toContain(
      "/dfi/analytics",
    );
    expect(
      currentItem(
        navGroups({ ...OFF, dfi: true, dfiAnalytics: true }),
        "/dfi/analytics",
      ),
    ).toBe("dfiAnalytics");
  });

  it("links the read-only audit screen under the settings group", () => {
    expect(hrefs(OFF)).toContain("/governance");
    expect(currentItem(navGroups(OFF), "/governance")).toBe("governance");
  });

  it("links the read-only administration screen beside the audit", () => {
    expect(hrefs(OFF)).toContain("/admin");
    expect(currentItem(navGroups(OFF), "/admin")).toBe("administration");
  });

  it("has no link for Team Context or Decision Flow unless each is on", () => {
    expect(hrefs(OFF)).not.toContain("/tci");
    expect(hrefs(OFF)).not.toContain("/dfi");
    expect(hrefs({ dfi: false, tci: true })).toContain("/tci");
    expect(hrefs({ dfi: false, tci: true })).not.toContain("/dfi");
    expect(hrefs({ dfi: true, tci: false })).toContain("/dfi");
    expect(hrefs({ dfi: true, tci: false })).not.toContain("/tci");
    expect(hrefs(ON)).toEqual(expect.arrayContaining(["/tci", "/dfi"]));
  });

  it("always links the communication draft, which saves nothing", () => {
    expect(hrefs(OFF)).toContain("/collaboration/communication");
    expect(currentItem(navGroups(OFF), "/collaboration/communication")).toBe(
      "communication",
    );
  });

  it("always links the lead preparation in the workspace group", () => {
    const groups = navGroups(OFF);
    const workspace = groups.find((g) => g.id === "workspace")!;
    expect(workspace.items.map((i) => i.href)).toContain(
      "/collaboration/leadership",
    );
    expect(currentItem(groups, "/collaboration/leadership")).toBe("leadership");
  });

  it("always links the rule review in the workspace group", () => {
    const groups = navGroups(OFF);
    const workspace = groups.find((g) => g.id === "workspace")!;
    expect(workspace.items.map((i) => i.href)).toContain(
      "/team-improvement/rules",
    );
    expect(currentItem(groups, "/team-improvement/rules")).toBe(
      "ruleEvolution",
    );
  });

  it("always links the work design under Team Design", () => {
    const groups = navGroups(OFF);
    const team = groups
      .flatMap((g) => g.items)
      .find((i) => i.id === "teamDesign");
    expect(team?.children?.map((c) => c.href)).toEqual(["/team-design/work"]);
    expect(currentItem(groups, "/team-design/work")).toBe("workDesign");
  });

  it("always links the AI output review, and marks it rather than Growth Studio", () => {
    expect(hrefs(OFF)).toContain("/growth/review");
    expect(currentItem(navGroups(OFF), "/growth/review")).toBe("aiReview");
    const on = navGroups({ ...OFF, growth: true });
    expect(currentItem(on, "/growth/review")).toBe("aiReview");
    expect(currentItem(on, "/growth")).toBe("growthStudio");
  });

  it("links the asset library under Team Context, and only when Team Context is on", () => {
    expect(hrefs(OFF)).not.toContain("/tci/assets");
    expect(hrefs({ dfi: true, tci: false })).not.toContain("/tci/assets");
    const groups = navGroups({ dfi: false, tci: true });
    const team = groups
      .flatMap((g) => g.items)
      .find((i) => i.id === "teamContext");
    expect(team?.children?.map((c) => c.href)).toEqual(["/tci/assets"]);
    expect(currentItem(groups, "/tci/assets")).toBe("tciAssets");
    expect(currentItem(groups, "/tci")).toBe("teamContext");
  });

  it("lists no area whose route does not exist yet (no dead links)", () => {
    const all = hrefs(ON);
    for (const dead of [
      "/collaboration",
      "/team-improvement",
      "/insights",
      "/career-partner",
    ]) {
      expect(all).not.toContain(dead);
    }
  });

  it("lists every link once", () => {
    const all = hrefs(ON);
    expect(new Set(all).size).toBe(all.length);
  });

  it("puts Home first and Settings last", () => {
    const groups = navGroups(ON);
    expect(groups[0]?.items[0]?.href).toBe("/");
    const lastGroup = groups[groups.length - 1];
    expect(lastGroup?.items[lastGroup.items.length - 1]?.href).toBe(
      "/settings",
    );
  });
});

describe("currentItem — the one link that is the page in view", () => {
  const groups = navGroups(ON);
  it.each([
    ["/", "home"],
    ["/network", "myNetwork"],
    ["/network/health", "networkHealth"],
    ["/people", "discovery"],
    ["/people/00000000-0000-0000-0000-000000000001", "discovery"],
    ["/connect", "connect"],
    ["/scout", "scout"],
    ["/tste/scenarios", "teamDesign"],
    ["/tste/audit", "teamDesign"],
    ["/settings", "settings"],
    ["/settings/privacy", "privacy"],
    ["/recommendations", "recommendations"],
    ["/tci", "teamContext"],
    ["/dfi", "decisionFlow"],
    ["/dfi/policies", "dfiPolicies"],
    ["/dfi/continuity", "dfiContinuity"],
  ])("%s marks %s", (path, id) => {
    expect(currentItem(groups, path)).toBe(id);
  });

  it("marks the child, not its parent, so only one link is current", () => {
    expect(currentItem(groups, "/network/health")).toBe("networkHealth");
    expect(currentItem(groups, "/settings/privacy")).toBe("privacy");
  });

  it("marks nothing for a page that has no link, and nothing for an unknown path", () => {
    expect(currentItem(groups, "/ramp")).toBeNull();
    expect(currentItem(groups, "/unknown")).toBeNull();
    expect(currentItem(groups, null)).toBeNull();
  });

  it("does not treat a path that only starts with the same letters as inside the area", () => {
    expect(currentItem(groups, "/networking")).toBeNull();
    expect(currentItem(groups, "/settingsx")).toBeNull();
  });
});

describe("isInArea", () => {
  const network = navGroups(OFF)
    .flatMap((g) => g.items)
    .find((i) => i.id === "myNetwork") as NavItem;
  it("is open for the area and for its child, and closed for others", () => {
    expect(isInArea(network, "myNetwork")).toBe(true);
    expect(isInArea(network, "networkHealth")).toBe(true);
    expect(isInArea(network, "settings")).toBe(false);
    expect(isInArea(network, null)).toBe(false);
  });
});
