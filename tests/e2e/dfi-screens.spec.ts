import { expect, test, type Page } from "@playwright/test";

// The Decision Flow screens: the rules and delegation (UI-21), the work while a judgment is
// pending (UI-22) and the inbox with its Decision Brief (UI-03). They need an API with synthetic
// data and NETWORK_COMPASS_DFI on. Each test stands alone. The last one files one judgment request
// (a write), and one PL test writes a task plan and clears it again; run this file after a fresh `make demo-reset-host` if exact counts matter elsewhere.

test.setTimeout(180_000);

async function as(page: Page, role: string) {
  await page.addInitScript(
    ([r]) => {
      sessionStorage.setItem("dfi-role", r as string);
      sessionStorage.setItem("dfi-actor", `e2e-${r}`);
    },
    [role],
  );
}

async function noSideways(page: Page, label: string) {
  const over = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(over, label).toBeLessThanOrEqual(0);
}

test.beforeEach(async ({ request }) => {
  const features = await request.get("/api/dfi/features");
  test.skip(
    !features.ok() || !(await features.json()).dfi,
    "Decision Flow is off",
  );
});

test("the rules page shows the rules, L4 as not delegable, and nothing to change", async ({
  page,
}) => {
  await as(page, "pl");
  await page.goto("/dfi/policies", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "判断の規則と委任" }),
  ).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("dfi-rule").first()).toBeVisible({
    timeout: 60_000,
  });
  expect(await page.getByTestId("dfi-rule").count()).toBeGreaterThanOrEqual(4);
  await expect(page.getByTestId("dfi-formal-route")).toContainText(
    "委任できません",
  );
  await expect(
    page.getByRole("button", { name: "規則の変更を提案する" }),
  ).toBeDisabled();
  await expect(page.getByTestId("dfi-delegation").first()).toContainText(
    "いま有効",
  );
  // the rules and the ledger say where they came from, and that this is a copy
  for (const id of ["dfi-policy-source", "dfi-delegation-source"]) {
    await expect(page.getByTestId(id)).toContainText("正本の版 synthetic-v1");
    await expect(page.getByTestId(id)).toContainText("読み取り専用の写し");
  }
  await expect(page.locator("aside [aria-current='page']")).toHaveText(
    "判断の規則と委任",
  );
  await page.setViewportSize({ height: 900, width: 390 });
  await noSideways(page, "/dfi/policies at 390px");
});

test("a member reads the rules but not the delegation ledger, and an administrator reads neither", async ({
  page,
}) => {
  await as(page, "member");
  await page.goto("/dfi/policies", { waitUntil: "domcontentloaded" });
  await expect(page.getByTestId("dfi-rule").first()).toBeVisible({
    timeout: 90_000,
  });
  await expect(page.getByTestId("dfi-delegations-closed")).toContainText(
    "この立場では、委任の台帳は見られません",
  );
  await expect(page.getByTestId("dfi-delegation")).toHaveCount(0);
});

test("an administrator is refused the rules without a retry button", async ({
  page,
}) => {
  await as(page, "admin");
  await page.goto("/dfi/policies", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("alert").filter({ hasText: "許可されていません" }),
  ).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("dfi-rule")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "再試行" })).toHaveCount(0);
});

test("the work page sorts tasks into five columns and gives a member no control", async ({
  page,
}) => {
  await as(page, "member");
  await page.goto("/dfi/continuity", { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: "判断待ちの間の業務" }),
  ).toBeVisible({ timeout: 90_000 });
  const columns = page.getByTestId("continuity-column");
  await expect(columns).toHaveCount(5, { timeout: 60_000 });
  await expect(columns.locator("h2")).toContainText([
    "判断を待つ",
    "判断を待たずに進められる準備作業",
    "依存が不明のため止める",
    "判断待ちなし",
    "実行できる",
  ]);
  const cards = page.getByTestId("continuity-task");
  expect(await cards.count()).toBeGreaterThan(0);
  // No PL has declared a plan yet, and the page says so on every card (and stops each task).
  for (const text of await cards.allTextContents()) {
    expect(text.match(/情報未確認/g)?.length).toBe(3);
  }
  for (const column of await columns.all()) {
    await expect(column.getByRole("button")).toHaveCount(0);
  }
  await page.setViewportSize({ height: 900, width: 390 });
  await noSideways(page, "/dfi/continuity at 390px");
});

test("a PL declares a plan, the task moves to 実行できる, and clearing it stops the task again", async ({
  page,
}) => {
  await as(page, "pl");
  await page.goto("/dfi/continuity", { waitUntil: "domcontentloaded" });
  const card = page
    .getByTestId("continuity-task")
    .filter({ hasText: "task-01" });
  await expect(card).toBeVisible({ timeout: 90_000 });
  await expect(card.getByTestId("continuity-readiness")).toContainText(
    "不明のため止める",
  );
  await card.getByText("計画を書く・変える（PL）").click();
  const options = await card
    .getByLabel("必要な権限の段階")
    .locator("option")
    .allTextContents();
  expect(options.some((o) => o.includes("L4"))).toBe(false);
  await card.getByLabel("必要な権限の段階").selectOption("l3");
  await card.getByLabel("期限").fill("2099-01-01");
  await card.getByRole("button", { name: "計画を保存する" }).click();
  const ready = page
    .getByTestId("continuity-column")
    .filter({ has: page.getByRole("heading", { name: /^実行できる/ }) });
  const moved = ready
    .getByTestId("continuity-task")
    .filter({ hasText: "task-01" });
  await expect(moved).toBeVisible({ timeout: 30_000 });
  await expect(moved.getByTestId("continuity-readiness")).toHaveText(
    /実行できる/,
  );
  await expect(moved).toContainText("2099-01-01");
  // after a reload it is still there (it is stored), and a member sees it too
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(
    ready.getByTestId("continuity-task").filter({ hasText: "task-01" }),
  ).toBeVisible({
    timeout: 60_000,
  });
  // put it back, so other tests start from the same place
  const again = ready
    .getByTestId("continuity-task")
    .filter({ hasText: "task-01" });
  await again.getByText("計画を書く・変える（PL）").click();
  await again.getByRole("button", { name: "計画を消す（不明に戻す）" }).click();
  await expect(
    page
      .getByTestId("continuity-task")
      .filter({ hasText: "task-01" })
      .getByTestId("continuity-readiness"),
  ).toContainText("不明のため止める", { timeout: 30_000 });
});

test("the inbox and the Brief sit side by side on a wide screen and stack below 1100px", async ({
  page,
  request,
}) => {
  // One judgment request, filed through the same door the screen uses.
  await as(page, "pl");
  await page.goto("/dfi", { waitUntil: "domcontentloaded" });
  const origin = new URL(page.url()).origin;
  // A new title each run, so the test can be run again against the same data.
  const question = `E2E: 検証対象を追加するか ${Date.now()}`;
  const created = await request.post("/api/dfi/requests", {
    data: {
      dueAt: new Date(Date.now() + 2 * 86_400_000).toISOString(),
      decisionType: "verification_scope_change",
      options: ["追加する", "見送る"],
      projectRef: "project-demo-a",
      question,
      sourceRefs: [],
      taskRef: "task-02",
    },
    headers: {
      "X-DFI-Actor": "e2e-member",
      "X-DFI-Role": "member",
      origin,
    },
  });
  expect(created.status()).toBe(201);
  const id = (await created.json()).request.requestId as string;
  const submitted = await request.post(`/api/dfi/requests/${id}/submit`, {
    headers: {
      "X-DFI-Actor": "e2e-member",
      "X-DFI-Role": "member",
      origin,
    },
  });
  expect(submitted.status()).toBe(200);

  await page.setViewportSize({ height: 1000, width: 1440 });
  await page.reload({ waitUntil: "domcontentloaded" });
  const row = page.getByRole("button", { name: question });
  await expect(row).toBeVisible({ timeout: 90_000 });
  const box = async (selector: string) =>
    page.locator(selector).evaluate((el) => {
      const r = el.getBoundingClientRect();
      return { left: Math.round(r.left), top: Math.round(r.top) };
    });
  await expect(page.locator(".dfi-bench-brief")).toContainText(
    "左の受信箱から依頼を選ぶと",
  );
  await row.click();
  await expect(page.getByRole("region", { name: "依頼の詳細" })).toBeVisible();
  await expect(page.locator(".dfi-bench-brief h4")).toHaveText([
    "何を判断するか",
    "選択肢と根拠",
    "リスクと期限",
    "段階と権限",
  ]);
  await expect(page.locator(".dfi-bench-brief")).toContainText("情報未確認");
  await expect(page.locator(".dfi-bench-brief")).toContainText(
    "どれが推奨かを決めません",
  );
  const wideInbox = await box(".dfi-bench-inbox");
  const wideBrief = await box(".dfi-bench-brief");
  expect(wideBrief.left).toBeGreaterThan(wideInbox.left + 200);
  expect(Math.abs(wideBrief.top - wideInbox.top)).toBeLessThan(5);
  await noSideways(page, "/dfi at 1440px");

  await page.setViewportSize({ height: 1000, width: 1000 });
  await expect
    .poll(async () => (await box(".dfi-bench-brief")).left)
    .toBe((await box(".dfi-bench-inbox")).left);
  expect((await box(".dfi-bench-brief")).top).toBeGreaterThan(
    (await box(".dfi-bench-inbox")).top,
  );
  await noSideways(page, "/dfi at 1000px");
  await page.setViewportSize({ height: 900, width: 390 });
  await noSideways(page, "/dfi at 390px");
});

test("a request filed with a purpose and an impact shows both in its Brief, also after a reload", async ({
  page,
}) => {
  // One stamp names this run's request, so a rerun on the same database opens its own.
  const stamp = Date.now();
  const question = `E2E: 目的と影響を書いた依頼 ${stamp}`;
  const purpose = `E2E 目的 ${stamp}`;
  const impact = `E2E 影響 ${stamp}`;
  await as(page, "member");
  await page.goto("/dfi", { waitUntil: "domcontentloaded" });
  await page.getByLabel("判断してほしいこと").fill(question);
  await page.getByLabel("目的", { exact: true }).fill(purpose);
  await page.getByLabel("判断しない場合の影響").fill(impact);
  await page.getByRole("button", { name: "下書きとして作る" }).click();
  const brief = page.locator(".dfi-bench-brief");
  await expect(brief).toContainText(purpose, { timeout: 60_000 });
  await expect(brief).toContainText(impact);
  // Written, so neither field is unconfirmed any more.
  await expect(brief.getByText("情報未確認")).toHaveCount(0);
  // It is still there after a reload and a fresh open of the request.
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: new RegExp(question) }).click();
  await expect(page.locator(".dfi-bench-brief")).toContainText(purpose);
});
