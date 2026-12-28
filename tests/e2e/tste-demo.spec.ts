import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

test.describe.configure({ mode: "serial" });

const SERVER_WAIT = { timeout: 30_000 };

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

test.beforeEach(async ({ page, request }) => {
  await skipWithoutTeamDesign(request);
  await page.addInitScript(() => {
    sessionStorage.setItem("tste-role", "pl");
    sessionStorage.setItem("tste-actor", "");
  });
});

async function openReplanning(page: Page) {
  await page.goto("/tste/replanning");
  await expect(
    page.getByLabel("データセット").locator("option:checked"),
  ).toHaveText(/5人デモ/);
  await expect(
    page.getByRole("button", { name: "この変更で再計算" }),
  ).toBeDisabled();
}

async function recompute(page: Page) {
  const button = page.getByRole("button", { name: "この変更で再計算" });
  await expect(button).toBeEnabled(SERVER_WAIT);
  await button.click();
  await expect(
    page.getByRole("region", { name: "何が変わったか" }),
  ).toBeVisible(SERVER_WAIT);
}

test("E1 normal: compares the proposed scenarios and never calls one confirmed", async ({
  page,
}) => {
  await page.goto("/tste/scenarios");
  // Opening the page makes no run; exploring is an explicit step (v10 §6.1).
  await page
    .getByRole("button", { name: "シナリオを探索する" })
    .click(SERVER_WAIT);

  const tabs = page.getByRole("tablist", { name: "シナリオの切り替え" });
  await expect(tabs.getByRole("tab").first()).toBeVisible(SERVER_WAIT);
  expect(await tabs.getByRole("tab").count()).toBeGreaterThanOrEqual(2);
  await expect(tabs.getByRole("tab", { name: /Delivery/ })).toBeVisible();
  await expect(tabs.getByRole("tab", { name: /Balanced/ })).toBeVisible();
  await expect(
    page.getByText("Shadow Mode（実配置への書き込みなし）"),
  ).toBeVisible();
  await expect(page.getByText("架空データ").first()).toBeVisible();

  const compare = page.getByRole("button", { name: "この案を比較" });
  await tabs.getByRole("tab", { name: /Delivery/ }).click();
  await compare.click();
  await tabs.getByRole("tab", { name: /Balanced/ }).click();
  await page.getByRole("button", { name: "この案を比較" }).click();
  await expect(
    page.getByRole("region", { name: /案の比較（2 案）/ }),
  ).toBeVisible();

  await expect(page.getByText("実行可能（全条件が確認済み）")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: /配置を確定|確定する/ }),
  ).toHaveCount(0);
});

test("E2 senior absent: shows the affected role, the missing cover and the review need", async ({
  page,
}) => {
  await openReplanning(page);
  await page
    .getByLabel("起きたこと")
    .selectOption({ label: "メンバーが不在になった" });
  await page
    .getByLabel("対象のメンバー")
    .selectOption({ label: "Aさん（架空）" });
  await recompute(page);

  await expect(
    page.getByRole("region", { name: "何が変わったか" }),
  ).toContainText("不在");
  const team = page.getByRole("region", { name: "現行チームへの影響" });
  await expect(team).toContainText("影響を受ける Role: AI設計");
  await expect(team.getByText("実行可能（全条件が確認済み）")).toHaveCount(0);

  const cover = page.getByRole("region", {
    name: "代替の支援と追加で必要なこと",
  });
  await expect(cover).toContainText("カバーできていない点");
  await expect(cover).toContainText("TEC-AIDESIGN");
  await expect(cover).toContainText("最終レビュー");
  await expect(cover).toContainText("Bさん（架空）");
  await expect(cover.getByText("承諾が必要").first()).toBeVisible();
  await expect(page.getByText("配置の変更や確定は行いません")).toBeVisible();
});

test("E3 demand surge: explains the role nobody can take and the added review", async ({
  page,
}) => {
  await openReplanning(page);
  await page
    .getByLabel("起きたこと")
    .selectOption({ label: "顧客の要求が増えた（Role の条件が増える）" });
  await page.getByLabel("対象の Role").selectOption({ label: "QA" });
  await page.getByLabel("追加の稼働").fill("40");
  await page.getByLabel("追加のレビュー接点").fill("2");
  await recompute(page);

  await expect(
    page.getByRole("region", { name: "何が変わったか" }),
  ).toContainText("稼働 +40h/週");
  const failure = page.getByRole("region", {
    name: "案を生成できませんでした",
  });
  await expect(failure).toContainText("条件を満たす候補がいない Role: QA");
  await expect(
    failure.getByRole("heading", { name: "安全な代替策" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "代替の支援と追加で必要なこと" }),
  ).toContainText("レビュー接点を週2回追加");
});

test("E4 coordination issue: improves how the team works without changing anyone", async ({
  page,
}) => {
  await openReplanning(page);
  await page
    .getByLabel("起きたこと")
    .selectOption({ label: "拠点間で認識相違が起きている（人は変えない）" });
  await recompute(page);

  const operating = page.getByRole("region", {
    name: "現行チームの運営改善案（人員は変更しません）",
  });
  await expect(operating).toBeVisible();
  await expect(operating).toContainText("同期時間");
  await expect(operating).toContainText("決定の記録");
  await expect(page.getByText("拠点間の認識相違への対応")).toBeVisible();
  await expect(
    page.getByRole("region", { name: "現行チームへの影響" }),
  ).toContainText("必須条件の判定に変化はありません");
});

test("E5 stretch wish: keeps the stretch behind a review that still awaits acceptance", async ({
  page,
}) => {
  await openReplanning(page);
  await page
    .getByLabel("起きたこと")
    .selectOption({ label: "本人が Stretch 希望を公開した" });
  await page
    .getByLabel("対象のメンバー")
    .selectOption({ label: "Eさん（架空）" });
  await page.getByRole("checkbox", { name: "TEC-AIDESIGN" }).check();
  await recompute(page);

  await expect(
    page.getByText("Eさん（架空） が Stretch 希望を公開（TEC-AIDESIGN）"),
  ).toBeVisible();
  const after = page.getByRole("region", { name: "変更後に作成できる案" });
  await expect(after).toContainText("Growth");

  await page
    .getByRole("link", { name: "この結果をシナリオ比較画面で開く" })
    .click();
  await page
    .getByRole("tablist", { name: "シナリオの切り替え" })
    .getByRole("tab", { name: /Growth/ })
    .click();
  const panel = page.getByRole("tabpanel");
  await expect(panel).toContainText("Stretch（レビュー付き）");
  await expect(panel).toContainText("承諾待ち");
  await expect(panel.getByText("実行可能（全条件が確認済み）")).toHaveCount(0);
});
