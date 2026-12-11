/**
 * VS003 E2E tests — NC-012 through NC-016
 *
 * Covers:
 *   NC-012 Home screen + RECONNECT recommendations
 *   NC-013 DISCOVER recommendations
 *   NC-014 Home feed: network updates + insight
 *   NC-015 Network Ramp (eligible / not eligible)
 *   NC-016 Group Interaction Capture
 *   NC-017 Group capture UI: initial candidates without search input
 */

import { expect, test } from "@playwright/test";

// ---------------------------------------------------------------------------
// NC-012 / NC-013 / NC-014 — Home screen
// ---------------------------------------------------------------------------

test("home screen renders heading and navigation (NC-012)", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: "おかえりなさい" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "マイネットワークを開く" }),
  ).toBeVisible();
});

test("RECONNECT section appears with recommendation cards (NC-012)", async ({
  page,
}) => {
  await page.goto("/");
  const reconnect = page.getByRole("region", {
    name: /再びつながりたい人/,
  });
  await expect(reconnect).toBeVisible({ timeout: 10_000 });
  const cards = reconnect.locator(".rec-reconnect-item");
  await expect(cards).toHaveCount(await cards.count());
  expect(await cards.count()).toBeGreaterThan(0);
});

test("DISCOVER section appears with recommendation cards (NC-013)", async ({
  page,
}) => {
  await page.goto("/");
  const discover = page.getByRole("region", {
    name: /新しくつながれそうな人/,
  });
  await expect(discover).toBeVisible({ timeout: 10_000 });
  const cards = discover.locator(".ramp-home-card");
  expect(await cards.count()).toBeGreaterThan(0);
});

test("home feed shows network updates section (NC-014)", async ({ page }) => {
  // The section lists only events of the last 30 days, and the demo data is dated. So the feed is
  // answered here with one recent event, and this checks how it is shown, not the demo's dates.
  await page.route("**/api/home-feed", async (route) => {
    await route.fulfill({
      body: JSON.stringify({
        insight: { activeCount: 3, dormantCount: 1, text: "x" },
        networkUpdates: [
          {
            label: "Shimizu Emi さんと交流しました",
            occurredAt: new Date().toISOString(),
            person: { displayName: "Shimizu Emi", personId: "p-1" },
            type: "INTERACTION_RECORDED",
          },
        ],
      }),
      contentType: "application/json",
      status: 200,
    });
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "最近の動き" })).toBeVisible({
    timeout: 10_000,
  });
  const updates = page.getByRole("list", { name: "ネットワーク更新" });
  await expect(updates).toBeVisible();
  const items = updates.locator("li");
  expect(await items.count()).toBeGreaterThan(0);
});

test("insight card appears on home screen (NC-014)", async ({ page }) => {
  await page.goto("/");
  const insight = page.getByRole("note", { name: "ネットワークインサイト" });
  await expect(insight).toBeVisible({ timeout: 10_000 });
  const text = await insight.locator(".insight-big-text").textContent();
  expect(text).toBeTruthy();
  expect(text!.length).toBeGreaterThan(0);
});

test("clicking RECONNECT card navigates to /network with focus param (NC-012)", async ({
  page,
}) => {
  await page.goto("/");
  const reconnect = page.getByRole("region", { name: /再びつながりたい人/ });
  await expect(reconnect).toBeVisible({ timeout: 10_000 });
  const firstCard = reconnect.locator(".rec-reconnect-item").first();
  await firstCard.locator(".rec-reconnect-main").click();
  await expect(page).toHaveURL(/\/network\?focus=/);
});

// ---------------------------------------------------------------------------
// NC-015 — Network Ramp
// ---------------------------------------------------------------------------

test("/ramp redirects to / for non-eligible user (P001) (NC-015)", async ({
  page,
}) => {
  await page.goto("/ramp");
  await expect(page).toHaveURL("/", { timeout: 8_000 });
});

test("/ramp renders ramp page for eligible new joiner (NC-015)", async ({
  page,
}) => {
  await page.route("**/api/network-ramp", async (route) => {
    await route.fulfill({
      body: JSON.stringify({
        eligible: true,
        phase: "BELONG",
        phaseLabel: "まずは顔を覚えてもらいましょう",
        insight:
          "入社してまもなく30日が経ちます。まずはチームメンバーと話してみましょう。",
        recommendations: [
          {
            person: {
              personId: "00000000-0000-0000-0000-000000000201",
              displayName: "Shibuya Yohei",
              role: "Analyst",
            },
            reasonCodes: ["ORG_PROXIMITY"],
            score: 0.9,
          },
        ],
      }),
      contentType: "application/json",
      status: 200,
    });
  });

  await page.goto("/ramp");
  await expect(
    page.getByRole("heading", { level: 1, name: "ネットワークを育てましょう" }),
  ).toBeVisible({ timeout: 8_000 });
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "まずは顔を覚えてもらいましょう" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: /まずつながりたい人/ }),
  ).toBeVisible();
});

test("RAMP section on home is hidden for non-eligible P001 (NC-015)", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: "おかえりなさい" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "まずつながりたい人" }),
  ).toHaveCount(0);
});

// ---------------------------------------------------------------------------
// NC-016 / NC-017 — Group Interaction Capture
// ---------------------------------------------------------------------------

test("capture form shows initial candidates without search input (NC-017)", async ({
  page,
}) => {
  await page.goto("/network");
  const search = page.getByRole("combobox", { name: "人を検索" });
  await search.fill("Shimizu");
  await page.getByRole("option", { name: /Shimizu Emi/ }).click();
  await expect(
    page.getByRole("heading", { level: 2, name: "Shimizu Emi" }),
  ).toBeVisible();

  await page.getByRole("button", { name: /接点を記録/ }).click();
  await expect(
    page.getByRole("heading", { level: 2, name: "接点を記録" }),
  ).toBeVisible();

  // NC-017: candidates must appear without any search input
  const candidateList = page.getByRole("list", { name: "検索結果" });
  await expect(candidateList).toBeVisible({ timeout: 6_000 });
  const candidates = candidateList.locator("li");
  expect(await candidates.count()).toBeGreaterThan(0);
});

test("capture form anchor person is pre-selected and cannot be deselected (NC-016)", async ({
  page,
}) => {
  await page.goto("/network");
  const search = page.getByRole("combobox", { name: "人を検索" });
  await search.fill("Shimizu");
  await page.getByRole("option", { name: /Shimizu Emi/ }).click();
  await page.getByRole("button", { name: /接点を記録/ }).click();

  // Anchor (P018) shown as chip — not a checkbox
  await expect(page.locator(".capture-group-anchor")).toContainText(
    "Shimizu Emi",
  );
  // Counter starts at 1 (anchor always selected)
  await expect(page.locator(".capture-group-count")).toContainText(
    "1 名選択中",
  );
});

test("capture form allows selecting additional people via checkbox (NC-016)", async ({
  page,
}) => {
  await page.goto("/network");
  const search = page.getByRole("combobox", { name: "人を検索" });
  await search.fill("Shimizu");
  await page.getByRole("option", { name: /Shimizu Emi/ }).click();
  await page.getByRole("button", { name: /接点を記録/ }).click();

  // Wait for candidates to appear (NC-017 fix)
  const candidateList = page.getByRole("list", { name: "検索結果" });
  await expect(candidateList).toBeVisible({ timeout: 6_000 });

  // Select first available candidate
  const firstCheckbox = candidateList.locator("input[type=checkbox]").first();
  await firstCheckbox.check();
  await expect(page.locator(".capture-group-count")).toContainText(
    "2 名選択中",
  );

  // The selected person appears in chip list
  await expect(page.locator(".capture-group-chips")).toBeVisible();
});

test("capture form enforces 5-person maximum (NC-016)", async ({ page }) => {
  // Mock search to return 6 people so we can try to exceed the limit
  const fakePeople = Array.from({ length: 6 }, (_, i) => ({
    person: {
      personId: `00000000-0000-0000-0000-0000000000${String(i + 10).padStart(2, "0")}`,
      displayName: `Fake Person ${i + 1}`,
      role: "Analyst",
    },
    connectionType: "DIRECT",
    relationshipState: "ACTIVE",
    relationshipLabel: "最近も続いているつながり",
    connectionPath: [],
    commonContext: {
      mutualConnections: [],
      activities: [],
      communities: [],
      skills: [],
      projects: [],
    },
  }));

  await page.goto("/network");
  const search = page.getByRole("combobox", { name: "人を検索" });
  await search.fill("Shimizu");
  await page.getByRole("option", { name: /Shimizu Emi/ }).click();
  // Only now: the anchor was found by the real search, and the candidate list gets six people.
  await page.route("**/api/people/search*", async (route) => {
    await route.fulfill({
      body: JSON.stringify({ items: fakePeople, nextCursor: null }),
      contentType: "application/json",
      status: 200,
    });
  });

  await page.getByRole("button", { name: /接点を記録/ }).click();

  const candidateList = page.getByRole("list", { name: "検索結果" });
  await expect(candidateList).toBeVisible({ timeout: 6_000 });

  const checkboxes = candidateList.locator("input[type=checkbox]");
  // Check first 4 (anchor is already 1, so total becomes 5)
  for (let i = 0; i < 4; i++) {
    await checkboxes.nth(i).check();
  }
  await expect(page.locator(".capture-group-count")).toContainText(
    "5 名選択中",
  );

  // 5th checkbox (index 4) should be disabled since we're at max
  const fifthCheckbox = checkboxes.nth(4);
  await expect(fifthCheckbox).toBeDisabled();
});
