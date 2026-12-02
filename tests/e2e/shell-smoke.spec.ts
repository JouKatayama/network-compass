import { expect, test } from "@playwright/test";

// The minimum that must stay true while the outer shell is replaced: the three main screens open,
// each has the main navigation with the same links, a heading, and throws no script error.
// Each test is independent (no serial mode), so one failure does not hide the others.

const SCREENS = [
  { heading: /./, name: "ホーム", path: "/" },
  { heading: /My Network/, name: "マイネットワーク", path: "/network" },
  { heading: /プロフィール設定/, name: "設定", path: "/settings" },
] as const;

for (const screen of SCREENS) {
  test(`${screen.name} (${screen.path}) opens with the navigation and a heading`, async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));

    const response = await page.goto(screen.path);
    expect(response?.status()).toBe(200);

    const nav = page.getByRole("complementary", { name: "メインナビゲーション" });
    await expect(nav).toBeVisible();
    for (const link of ["ホーム", "マイネットワーク", "設定"]) {
      await expect(nav.getByRole("link", { name: link })).toBeVisible();
    }
    await expect(
      page.getByRole("heading", { level: 1, name: screen.heading }),
    ).toBeVisible();
    expect(errors).toEqual([]);
  });
}

test("the links in the navigation reach the other screens", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("complementary", { name: "メインナビゲーション" });
  await nav.getByRole("link", { name: "マイネットワーク" }).click();
  await expect(page).toHaveURL(/\/network$/);
  await nav.getByRole("link", { name: "設定" }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await nav.getByRole("link", { name: "ホーム" }).click();
  await expect(page).toHaveURL(/\/$/);
});
