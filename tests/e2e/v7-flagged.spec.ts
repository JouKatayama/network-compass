import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

// The v7 screens that read the API behind a switch: the asset library (UI-26, Team Context), the
// details and withdrawal of an expert support request (UI-27) and the capacity outlook (UI-29), both
// in Team Design. Each test skips itself where its switch is off. They need an API with the demo
// synthetic data, freshly reset: the support request test sends one request and withdraws it again,
// and a withdrawn request stays as a record but counts for nothing.

test.describe.configure({ mode: "serial" });
test.setTimeout(180_000);

const SERVER_WAIT = { timeout: 60_000 };

// A production build forwards no demo identity (ADR-016), so until a verified identity exists, Team
// Design answers 401 AUTH_NOT_CONFIGURED there (as in the Docker Compose of CI). Nothing to test then.
async function skipWithoutTeamDesign(request: APIRequestContext) {
  const res = await request.get("/api/tste/datasets");
  const body = res.status() === 401 ? await res.json() : null;
  test.skip(
    body?.error?.code === "AUTH_NOT_CONFIGURED",
    "Team Design needs a verified identity in a production build",
  );
}

async function noSideways(page: Page, label: string) {
  const wide = await page.evaluate(() => {
    const width = window.innerWidth;
    return [...document.querySelectorAll("main *")]
      .filter((el) => {
        const box = el.getBoundingClientRect();
        return (
          box.width > 0 &&
          box.right > width + 1 &&
          getComputedStyle(el).position !== "fixed"
        );
      })
      .slice(0, 3)
      .map((el) => `${el.tagName.toLowerCase()}.${el.className}`);
  });
  expect(wide, label).toEqual([]);
}

async function openScenarios(page: Page) {
  await page.addInitScript(() => {
    sessionStorage.setItem("tste-role", "pl");
    sessionStorage.setItem("tste-actor", "");
  });
  await page.goto("/tste/scenarios", { waitUntil: "domcontentloaded" });
  await page
    .getByRole("button", { name: "シナリオを探索する" })
    .click(SERVER_WAIT);
  const tabs = page.getByRole("tablist", { name: "シナリオの切り替え" });
  await expect(tabs.getByRole("tab").first()).toBeVisible(SERVER_WAIT);
  return tabs;
}

test("the asset library lists only usable assets, with no owner name and no download", async ({
  page,
  request,
}) => {
  const features = await request.get("/api/tci/features");
  test.skip(
    !features.ok() || !(await features.json()).tci,
    "Team Context is off",
  );
  await page.setViewportSize({ height: 900, width: 390 });
  await page.addInitScript(() =>
    sessionStorage.setItem("tci-actor", "member-demo-03"),
  );
  await page.goto("/tci/assets", { waitUntil: "domcontentloaded" });
  const assets = page.getByTestId("tci-asset");
  await expect(assets.first()).toBeVisible(SERVER_WAIT);
  const count = await assets.count();
  expect(count).toBeGreaterThan(0);
  for (let i = 0; i < count; i++) {
    const card = assets.nth(i);
    await expect(card.getByTestId("tci-asset-owner")).toHaveText("情報未確認");
    await expect(
      card.getByRole("button", { name: "ダウンロード" }),
    ).toBeDisabled();
  }
  const text = (await page.getByRole("main").textContent()) ?? "";
  expect(text).not.toMatch(/%|％|人気|よく使われている順に|閲覧数/);
  await noSideways(page, "/tci/assets at 390px");
});

test("a support request carries its purpose and date, and the sender can withdraw it", async ({
  page,
  request,
}) => {
  await skipWithoutTeamDesign(request);
  // The button shows only once the requests already sent are known, so wait for them first;
  // checking before that would find no button and skip the test.
  const sentKnown = page.waitForResponse(
    (r) => /\/support-requests$/.test(new URL(r.url()).pathname) && r.ok(),
    SERVER_WAIT,
  );
  const tabs = await openScenarios(page);
  await sentKnown;
  // Find a scenario whose plan drafts support from an expert.
  const send = page.getByRole("button", { name: /^支援を依頼（\d+件）$/ });
  const count = await tabs.getByRole("tab").count();
  for (let i = 0; i < count && !(await send.isVisible()); i++)
    await tabs.getByRole("tab").nth(i).click();
  test.skip(
    !(await send.isVisible()),
    "no scenario drafts support in this data",
  );

  await page.getByText("依頼に目的と日付を添える（任意）").click();
  await page.getByLabel("依頼の目的").selectOption({ index: 1 });
  const purpose = await page
    .getByLabel("依頼の目的")
    .locator("option:checked")
    .textContent();
  await send.click();
  await expect(page.getByText(/件の支援依頼を送りました/)).toBeVisible(
    SERVER_WAIT,
  );

  const sent = page.getByTestId("tste-sent-request").last();
  await expect(sent).toContainText(purpose ?? "", SERVER_WAIT);
  await expect(sent).toContainText("返事待ち");
  await sent.getByRole("button", { name: "取り消す" }).click();
  await expect(sent).toContainText("取り消し済み", SERVER_WAIT);
  await expect(sent.getByRole("button", { name: "取り消す" })).toHaveCount(0);
  // A withdrawn request blocks no new one: the same request can be sent again.
  await expect(send).toBeEnabled(SERVER_WAIT);
});

test("the capacity outlook shows weeks and roles with no per-person rate", async ({
  page,
  request,
}) => {
  await skipWithoutTeamDesign(request);
  await page.setViewportSize({ height: 900, width: 390 });
  await openScenarios(page);
  await page
    .locator("footer")
    .getByRole("link", { name: "稼働の見通し" })
    .click();
  await expect(page).toHaveURL(/\/tste\/capacity\?/);
  await expect(
    page.getByRole("heading", { level: 1, name: "稼働の見通し" }),
  ).toBeVisible();
  await expect(page.getByTestId("tste-cap-summary")).toContainText(
    /ピークの週 \d+・判断できない週 \d+（全 \d+ 週）/,
    SERVER_WAIT,
  );
  expect(await page.getByTestId("tste-cap-week").count()).toBeGreaterThan(0);
  expect(await page.getByTestId("tste-cap-role").count()).toBeGreaterThan(0);
  const text = (await page.getByRole("main").textContent()) ?? "";
  // The page says it does not show 稼働率, so only numbers that would rate people are forbidden here.
  expect(text).not.toMatch(/%|％|高負荷|最適/);
  await noSideways(page, "/tste/capacity at 390px");
});

test("the week's review coordination is registered once and shows its time with no person rate", async ({
  page,
  request,
}) => {
  await skipWithoutTeamDesign(request);
  const features = await request.get("/api/tste/features");
  test.skip(
    !features.ok() || !(await features.json()).reviewCycles,
    "NETWORK_COMPASS_TSTE_REVIEW_CYCLES is off",
  );
  await page.addInitScript(() => {
    sessionStorage.setItem("tste-role", "pl");
    sessionStorage.setItem("tste-actor", "");
  });
  await page.setViewportSize({ height: 900, width: 390 });
  await page.goto("/tste/review-cycles", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "週のレビュー調整" }),
  ).toBeVisible();

  // A fresh demo has no cycle yet; a rerun finds the one registered before.
  const register = page.getByRole("button", {
    name: "合成の基準週（SYN-2027-W03）を登録する",
  });
  const totals = page.getByTestId("tste-cycle-totals");
  await expect(register.or(totals)).toBeVisible(SERVER_WAIT);
  if (await register.isVisible()) await register.click();

  await expect(totals).toContainText(
    /対象 \d+ 件のうち、足りている \d+・確認できれば足りる \d+・足りない \d+/,
    SERVER_WAIT,
  );
  await expect(page.getByTestId("tste-cycle-meta")).toContainText("架空データ");
  // Where the confirmed time goes, day by day, and what is left for a person to decide.
  expect(await page.getByTestId("tste-cycle-day-row").count()).toBeGreaterThan(
    0,
  );
  await expect(page.getByTestId("tste-cycle-decide")).toContainText(
    /どれを選ぶかは人が決めます|すべて足りています/,
  );
  expect(await page.getByTestId("tste-cycle-item").count()).toBeGreaterThan(0);
  expect(await page.getByTestId("tste-cycle-version").count()).toBeGreaterThan(
    0,
  );
  const text = (await page.getByRole("main").textContent()) ?? "";
  expect(text).not.toMatch(/%|％|スコア|高負荷|最適/);
  await noSideways(page, "/tste/review-cycles at 390px");
});
