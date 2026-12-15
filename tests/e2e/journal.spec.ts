import { expect, test, type Page } from "@playwright/test";

// The Learning Journal (UI-33): the member's own record. Needs an API with NETWORK_COMPASS_JOURNAL
// on and the web server with the same switch. It writes entries as the demo members and removes
// them again, so it leaves the database as it found it.

test.setTimeout(180_000);

test.beforeEach(async ({ request }) => {
  const features = await request.get("/api/journal/features");
  test.skip(
    !features.ok() || !(await features.json()).journal,
    "The Learning Journal is off",
  );
});

async function as(page: Page, actor: string) {
  await page.addInitScript(
    ([a]) => sessionStorage.setItem("journal-actor", a as string),
    [actor],
  );
}

async function open(page: Page) {
  await page.goto("/growth/journal", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "学びのジャーナル" }),
  ).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("journal-form")).toBeVisible({
    timeout: 60_000,
  });
}

test("a member writes, reloads, exports and deletes; another member sees nothing of it", async ({
  browser,
}) => {
  const text = `E2E の学び ${Date.now()}`;
  const mine = await browser.newPage();
  await as(mine, "e2e-journal-a");
  await open(mine);
  await expect(mine.getByTestId("journal-note")).toContainText("自分だけ");

  await mine.getByLabel("学んだこと").fill(text);
  await mine.getByLabel("次にやってみること（任意）").fill("次の一歩（E2E）");
  await mine.getByRole("button", { name: "記録する" }).click();
  const entry = mine.getByTestId("journal-entry").filter({ hasText: text });
  await expect(entry).toBeVisible({ timeout: 30_000 });
  await expect(entry).toContainText("次の一歩（E2E）");

  // stored: still there after a reload
  await mine.reload({ waitUntil: "domcontentloaded" });
  await expect(
    mine.getByTestId("journal-entry").filter({ hasText: text }),
  ).toBeVisible({ timeout: 60_000 });

  // change it
  await mine
    .getByTestId("journal-entry")
    .filter({ hasText: text })
    .getByRole("button", { name: "直す" })
    .click();
  await mine.getByLabel("学んだこと").fill(`${text}（直した）`);
  await mine.getByRole("button", { name: "変更を保存する" }).click();
  await expect(
    mine.getByTestId("journal-entry").filter({ hasText: `${text}（直した）` }),
  ).toBeVisible({ timeout: 30_000 });

  // take everything out as one file
  const download = mine.waitForEvent("download");
  await mine.getByRole("button", { name: "すべてを書き出す（JSON）" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(
    /^learning-journal-\d{4}-\d{2}-\d{2}\.json$/,
  );
  const path = await file.path();
  const doc = JSON.parse(
    await (await import("node:fs/promises")).readFile(path, "utf8"),
  );
  expect(doc.format).toBe("journal-export-v1");
  expect(JSON.stringify(doc.entries)).toContain(`${text}（直した）`);

  // another member sees none of it, in the list or in what they can export
  const other = await browser.newPage();
  await as(other, "e2e-journal-b");
  await open(other);
  await expect(other.getByTestId("journal-entry")).toHaveCount(0);
  await expect(other.locator("main")).not.toContainText(text);
  await other.close();

  // delete in two steps
  const again = mine.getByTestId("journal-entry").filter({ hasText: text });
  await again.getByRole("button", { name: "削除" }).click();
  await expect(again).toBeVisible();
  await again.getByRole("button", { name: "削除する" }).click();
  await expect(mine.getByTestId("journal-entry")).toHaveCount(0, {
    timeout: 30_000,
  });
  await mine.close();
});

test("deleting everything clears the member's journal after a confirmation", async ({
  page,
}) => {
  await as(page, "e2e-journal-c");
  await open(page);
  for (const learned of ["一つ目（E2E）", "二つ目（E2E）"]) {
    await page.getByLabel("学んだこと").fill(learned);
    await page.getByRole("button", { name: "記録する" }).click();
    await expect(
      page.getByTestId("journal-entry").filter({ hasText: learned }),
    ).toBeVisible({ timeout: 30_000 });
  }
  await page.getByRole("button", { name: "すべて削除", exact: true }).click();
  await expect(page.getByTestId("journal-entry")).toHaveCount(2);
  await page.getByRole("button", { name: "すべて削除する" }).click();
  await expect(page.getByTestId("journal-entry")).toHaveCount(0, {
    timeout: 30_000,
  });
  await expect(page.getByText(/まだ記録はありません/)).toBeVisible();
});

test("the page fits a phone and the nav has the link", async ({ page }) => {
  await as(page, "e2e-journal-d");
  await open(page);
  await expect(page.locator("aside [aria-current='page']")).toHaveText(
    "学びのジャーナル",
  );
  await page.setViewportSize({ height: 900, width: 390 });
  const over = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(over).toBeLessThanOrEqual(0);
});
