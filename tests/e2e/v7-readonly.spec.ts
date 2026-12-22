import { expect, test, type Page } from "@playwright/test";

// Two v7 screens that only read: the audit and feature states for an administrator (UI-35) and the
// Decision Flow totals by kind of judgment (UI-23). Neither sends a change, and neither shows a
// number about a person. The analytics test files and submits one judgment request first, and
// skips itself where its switch is off.

test.setTimeout(180_000);

const SERVER_WAIT = { timeout: 60_000 };

function watchWrites(page: Page): string[] {
  const writes: string[] = [];
  page.on("request", (r) => {
    if (!["GET", "HEAD"].includes(r.method()))
      writes.push(`${r.method()} ${r.url()}`);
  });
  return writes;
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
          getComputedStyle(el).position !== "fixed" &&
          // A wide table scrolls inside its own frame.
          !el.closest(".tste-table-wrap")
        );
      })
      .slice(0, 3)
      .map((el) => `${el.tagName.toLowerCase()}.${el.className}`);
  });
  expect(wide, label).toEqual([]);
}

test("the audit page reads five trails, changes nothing and never names who used a personal record", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await page.setViewportSize({ height: 900, width: 390 });
  await page.goto("/governance", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "監査と機能の状態" }),
  ).toBeVisible(SERVER_WAIT);
  const main = page.getByRole("main");
  await expect(main.getByTestId(/^governance-feature-/)).toHaveCount(
    5,
    SERVER_WAIT,
  );
  for (const id of ["tste", "dfi", "tci", "journal", "growth"]) {
    const section = main.getByTestId(`governance-${id}`);
    await expect(section).toBeVisible();
    await expect(section.getByRole("status")).toHaveCount(0, SERVER_WAIT);
  }
  for (const id of ["tci", "journal", "growth"]) {
    const section = main.getByTestId(`governance-${id}`);
    await expect(section).toContainText("誰の操作かは表示しません");
    await expect(
      section.getByRole("columnheader", { name: "操作者" }),
    ).toHaveCount(0);
  }
  // Nothing to switch or fill in: changes happen in the deployment settings.
  await expect(main.locator("button, input, select, textarea")).toHaveCount(0);
  expect(writes).toEqual([]);
  await noSideways(page, "/governance at 390px");
});

test("the analytics count judgments by kind for a PL, and a member is told who may read them", async ({
  page,
  request,
}) => {
  const features = await request.get("/api/dfi/features");
  const flags = features.ok() ? await features.json() : {};
  test.skip(!flags.analytics, "Decision Flow analytics is off");
  // One submitted judgment request, filed through the same door the screen uses, so there is a
  // kind to count (a write to the data, not from the page under test).
  const origin = new URL(features.url()).origin;
  const member = {
    "X-DFI-Actor": "e2e-member",
    "X-DFI-Role": "member",
    origin,
  };
  const created = await request.post("/api/dfi/requests", {
    data: {
      decisionType: "verification_scope_change",
      dueAt: new Date(Date.now() + 2 * 86_400_000).toISOString(),
      options: ["追加する", "見送る"],
      projectRef: "project-demo-a",
      question: `E2E: 集計に数える依頼 ${Date.now()}`,
      sourceRefs: [],
      taskRef: "task-02",
    },
    headers: member,
  });
  expect(created.status()).toBe(201);
  const id = (await created.json()).request.requestId as string;
  expect(
    (
      await request.post(`/api/dfi/requests/${id}/submit`, { headers: member })
    ).status(),
  ).toBe(200);
  const writes = watchWrites(page);
  await page.setViewportSize({ height: 900, width: 390 });
  await page.addInitScript(() => {
    sessionStorage.setItem("dfi-role", "pl");
    sessionStorage.setItem("dfi-actor", "e2e-pl");
  });
  await page.goto("/dfi/analytics", { waitUntil: "domcontentloaded" });
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: "判断の種類ごとの集計" }),
  ).toBeVisible(SERVER_WAIT);
  await expect(main.getByTestId("dfi-analytics-period")).toBeVisible(
    SERVER_WAIT,
  );
  await expect(main.getByRole("alert")).toHaveCount(0);
  await expect(main.getByRole("table")).toBeVisible(SERVER_WAIT);
  const headers = await main.getByRole("columnheader").allTextContents();
  for (const h of headers)
    expect(h).not.toMatch(/担当者|審査者|氏名|順位|ランキング/);
  const text = (await main.textContent()) ?? "";
  // The page says it makes no 順位, so only a rate or a score is forbidden in the text.
  expect(text).not.toMatch(/%|％|スコア/);
  expect(writes).toEqual([]);
  await noSideways(page, "/dfi/analytics at 390px");

  await page.evaluate(() => sessionStorage.setItem("dfi-role", "member"));
  await page.addInitScript(() => sessionStorage.setItem("dfi-role", "member"));
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(main.getByRole("note")).toContainText(
    "この集計を見られるのは、PL とスポンサーのロールです。",
    SERVER_WAIT,
  );
  await expect(main.getByRole("table")).toHaveCount(0);
});
