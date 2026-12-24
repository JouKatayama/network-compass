import { expect, test } from "@playwright/test";

// The minimum that must stay true while the outer shell is replaced: the three main screens open,
// each has the main navigation with the same links, a heading, and throws no script error.
// Each test is independent (no serial mode), so one failure does not hide the others.

const SCREENS = [
  { heading: /./, name: "ホーム", path: "/" },
  { heading: /My Network/, name: "マイネットワーク", path: "/network" },
  { heading: /プロフィール設定/, name: "設定", path: "/settings" },
  {
    heading: /公開範囲と同意/,
    name: "公開範囲と同意",
    path: "/settings/privacy",
  },
] as const;

for (const screen of SCREENS) {
  test(`${screen.name} (${screen.path}) opens with the navigation and a heading`, async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));

    const response = await page.goto(screen.path);
    expect(response?.status()).toBe(200);

    const nav = page.getByRole("complementary", {
      name: "メインナビゲーション",
    });
    await expect(nav).toBeVisible();
    // Exact names: "環境と設定" (the deployment's settings, UI-36) also contains 設定.
    for (const link of ["ホーム", "マイネットワーク", "公開・設定"]) {
      await expect(
        nav.getByRole("link", { exact: true, name: link }),
      ).toBeVisible();
    }
    await expect(
      page.getByRole("heading", { level: 1, name: screen.heading }),
    ).toBeVisible();
    await expect(page.locator(".synthetic-banner")).toContainText("合成データ");
    expect(errors).toEqual([]);
  });
}

test("the links in the navigation reach the other screens", async ({
  page,
}) => {
  await page.goto("/");
  const nav = page.getByRole("complementary", { name: "メインナビゲーション" });
  await nav.getByRole("link", { name: "マイネットワーク" }).click();
  await expect(page).toHaveURL(/\/network$/);
  await nav.getByRole("link", { exact: true, name: "公開・設定" }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await nav.getByRole("link", { name: "ホーム" }).click();
  await expect(page).toHaveURL(/\/$/);
});

test("on a phone the links sit behind a menu button that opens and closes", async ({
  page,
}) => {
  await page.setViewportSize({ height: 800, width: 390 });
  await page.goto("/");
  const nav = page.getByRole("complementary", { name: "メインナビゲーション" });
  const settings = nav.getByRole("link", { name: "公開・設定" });
  await expect(settings).toBeHidden();
  await nav.getByRole("button", { name: "メニューを開く" }).click();
  await expect(settings).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(settings).toBeHidden();
  await nav.getByRole("button", { name: "メニューを開く" }).click();
  await settings.click();
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("the page does not scroll sideways at 1440, 1024, 768 and 390 wide", async ({
  page,
}) => {
  for (const width of [1440, 1024, 768, 390]) {
    await page.setViewportSize({ height: 900, width });
    for (const path of ["/", "/network", "/settings"]) {
      await page.goto(path);
      await expect(page.locator(".synthetic-banner")).toBeVisible();
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      );
      expect(overflow, `${path} at ${width}px`).toBeLessThanOrEqual(0);
    }
  }
});

test("on a phone nothing inside the page is wider than the screen", async ({
  page,
}) => {
  // Five screens, each possibly compiled for the first time by a development server.
  test.setTimeout(240_000);
  await page.setViewportSize({ height: 800, width: 390 });
  // "/tci" shows its layout only where Team Context is turned on; elsewhere it shows a notice.
  for (const path of [
    "/",
    "/people",
    "/connect",
    "/scout",
    "/network/health",
    "/tci",
    "/settings/privacy",
  ]) {
    await page.goto(path, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible({
      timeout: 60_000,
    });
    // The page fills in as its data arrives.
    await page.waitForTimeout(2500);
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
        .slice(0, 5)
        .map((el) => `${el.tagName.toLowerCase()}.${el.className}`);
    });
    expect(wide, `${path} at 390px`).toEqual([]);
  }
});
