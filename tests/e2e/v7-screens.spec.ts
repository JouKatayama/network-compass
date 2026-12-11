import { expect, test, type Page } from "@playwright/test";

// The v7 screens added after the shell. Each test is independent and leaves what it touched as it
// found it. They need an API with synthetic data; the Team Context test needs NETWORK_COMPASS_TCI.

test.setTimeout(180_000);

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

test("recommendations keep the three kinds apart and fit a phone", async ({
  page,
}) => {
  await page.setViewportSize({ height: 900, width: 390 });
  await page.goto("/recommendations", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "おすすめ" }),
  ).toBeVisible({ timeout: 90_000 });
  const sections = page.getByTestId("studio-section");
  await expect(sections).toHaveCount(3);
  await expect(sections.locator("h2")).toHaveText([
    "つながりを取り戻す",
    "新しく出会う",
    "関係を築き始める",
  ]);
  await expect(page.getByTestId("studio-card").first()).toBeVisible({
    timeout: 60_000,
  });
  // No rank, score or priority on any card.
  const cards = await page.getByTestId("studio-card").allTextContents();
  for (const text of cards) expect(text).not.toMatch(/%|％|スコア|順位|優先/);
  await noSideways(page, "/recommendations at 390px");
});

test("agreeing to mutual profile views is asked for, and can be withdrawn", async ({
  page,
}) => {
  await page.goto("/settings/privacy", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "公開範囲と同意" }),
  ).toBeVisible({ timeout: 90_000 });
  const state = page.getByTestId("privacy-state-views");
  await expect(state).not.toContainText("読み込み中", { timeout: 30_000 });
  const withdraw = async () => {
    await page.getByRole("button", { name: "同意を取り消す" }).click();
    await page
      .getByRole("group", { name: "同意を取り消す" })
      .getByRole("button", { name: "取り消す" })
      .click();
  };
  if ((await state.textContent())?.includes("同意済み")) await withdraw();
  await expect(state).toContainText("未同意");

  await page.getByRole("button", { name: "同意する" }).click();
  await expect(state).toContainText("同意済み");
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(page.getByTestId("privacy-state-views")).toContainText(
    "同意済み",
    { timeout: 30_000 },
  );

  await withdraw();
  await expect(page.getByTestId("privacy-state-views")).toContainText("未同意");
});

test("the network health page counts in words, with no bar or percentage", async ({
  page,
}) => {
  await page.goto("/network/health", { waitUntil: "domcontentloaded" });
  await expect(page.getByTestId("health-active-count")).toContainText("/", {
    timeout: 90_000,
  });
  await expect(page.locator("[role='progressbar']")).toHaveCount(0);
  expect(await page.locator("main").innerText()).not.toMatch(/%|％/);
});

test("the first-30-days plan keeps a tick, and is the member's alone", async ({
  page,
  request,
}) => {
  const features = await request.get("/api/tci/features");
  test.skip(
    !features.ok() || !(await features.json()).tci,
    "Team Context is off",
  );
  await page.addInitScript(() =>
    sessionStorage.setItem("tci-actor", "member-demo-03"),
  );
  await page.goto("/tci", { waitUntil: "domcontentloaded" });
  const panel = page.getByTestId("tci-onboarding");
  await expect(panel).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("tci-onb-private")).toContainText(
    "PL・管理者を含め、ほかの人には見えず",
  );
  const box = panel.getByRole("checkbox", { name: /案件の目的を読む/ });
  const before = await box.isChecked();
  await box.click();
  await expect(box).toBeChecked({ checked: !before });
  await page.reload({ waitUntil: "domcontentloaded" });
  const again = page
    .getByTestId("tci-onboarding")
    .getByRole("checkbox", { name: /案件の目的を読む/ });
  await expect(again).toBeChecked({ checked: !before, timeout: 30_000 });
  await again.click();
  await expect(again).toBeChecked({ checked: before });
  // Another member sees none of it.
  await page.evaluate(() =>
    sessionStorage.setItem("tci-actor", "member-demo-02"),
  );
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(page.getByTestId("tci-onb-count")).toContainText("0 /", {
    timeout: 30_000,
  });
});

test("on a phone the person drawer starts below the strip and the top bar", async ({
  page,
}) => {
  await page.setViewportSize({ height: 900, width: 390 });
  await page.goto("/network", { waitUntil: "domcontentloaded" });
  const search = page.getByRole("combobox").first();
  await expect(search).toBeVisible({ timeout: 90_000 });
  await search.fill("a");
  await page.getByRole("option").first().click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible({ timeout: 30_000 });
  const bar = await page
    .locator(".synthetic-banner")
    .evaluate((el) => el.getBoundingClientRect().height);
  const top = await drawer.evaluate((el) => el.getBoundingClientRect().top);
  // The strip (30px) and the phone's top bar (56px) are above it.
  expect(top).toBeGreaterThanOrEqual(bar + 56 - 1);
  const close = page.getByRole("button", { name: "詳細を閉じる" });
  expect(
    await close.evaluate((el) => el.getBoundingClientRect().top),
  ).toBeGreaterThanOrEqual(bar + 56 - 1);
});
