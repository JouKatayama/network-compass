import { expect, test, type Page } from "@playwright/test";

// Growth Studio (UI-07): the member's own profile. Needs an API with NETWORK_COMPASS_GROWTH on and
// the web server with the same switch. It writes as demo members and removes it again, so it
// leaves the database as it found it.

test.setTimeout(180_000);

test.beforeEach(async ({ request }) => {
  const features = await request.get("/api/growth/features");
  test.skip(
    !features.ok() || !(await features.json()).growth,
    "Growth Studio is off",
  );
});

async function as(page: Page, actor: string) {
  await page.addInitScript(
    ([a]) => sessionStorage.setItem("journal-actor", a as string),
    [actor],
  );
}

async function open(page: Page) {
  await page.goto("/growth", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "成長のスタジオ" }),
  ).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("growth-form")).toBeVisible({
    timeout: 60_000,
  });
}

test("a member writes, reloads, exports and deletes; another member sees nothing of it", async ({
  browser,
}) => {
  const text = `E2E の取り組み ${Date.now()}`;
  const mine = await browser.newPage();
  await as(mine, "e2e-growth-a");
  await open(mine);
  await expect(mine.getByTestId("growth-note")).toContainText("自分だけ");
  await expect(mine.getByText(/まだ何も書かれていません/)).toBeVisible();

  await mine.getByLabel(/いま取り組みたいこと/).fill(text);
  await mine
    .getByLabel(/これまでの経験/)
    .fill("経験その1（E2E）\n経験その2（E2E）");
  await mine.getByRole("radio", { name: /Structured Support/ }).check();
  await mine.getByRole("button", { name: "保存する" }).click();
  await expect(mine.getByText("保存しました。")).toBeVisible({
    timeout: 30_000,
  });

  // stored: still there after a reload
  await mine.reload({ waitUntil: "domcontentloaded" });
  await expect(mine.getByLabel(/いま取り組みたいこと/)).toHaveValue(text, {
    timeout: 60_000,
  });
  await expect(mine.getByLabel(/これまでの経験/)).toHaveValue(
    "経験その1（E2E）\n経験その2（E2E）",
  );
  await expect(
    mine.getByRole("radio", { name: /Structured Support/ }),
  ).toBeChecked();

  // take everything out as one file
  const download = mine.waitForEvent("download");
  await mine.getByRole("button", { name: "すべてを書き出す（JSON）" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(
    /^growth-studio-\d{4}-\d{2}-\d{2}\.json$/,
  );
  const doc = JSON.parse(
    await (
      await import("node:fs/promises")
    ).readFile(await file.path(), "utf8"),
  );
  expect(doc.format).toBe("growth-export-v1");
  expect(doc.profile.focus).toEqual([text]);
  expect(doc.profile.supportMode).toBe("structured_support");

  // another member sees none of it
  const other = await browser.newPage();
  await as(other, "e2e-growth-b");
  await open(other);
  await expect(other.getByLabel(/いま取り組みたいこと/)).toHaveValue("");
  await expect(other.locator("main")).not.toContainText(text);
  await other.close();

  // delete in two steps
  await mine.getByRole("button", { name: "すべて削除", exact: true }).click();
  await expect(mine.getByLabel(/いま取り組みたいこと/)).toHaveValue(text);
  await mine.getByRole("button", { name: "すべて削除する" }).click();
  await expect(mine.getByLabel(/いま取り組みたいこと/)).toHaveValue("", {
    timeout: 30_000,
  });
  await expect(mine.getByText(/まだ何も書かれていません/)).toBeVisible();
  await mine.close();
});

test("the page has nothing that scores or recommends, and fits a phone", async ({
  page,
}) => {
  await as(page, "e2e-growth-c");
  await open(page);
  await expect(page.locator("aside [aria-current='page']")).toHaveText(
    "成長のスタジオ",
  );
  const text = (await page.locator("main").textContent()) ?? "";
  expect(text).not.toMatch(/%|％|スコア|順位|連続|達成|バッジ/);
  await page.setViewportSize({ height: 900, width: 390 });
  const over = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(over).toBeLessThanOrEqual(0);
});
