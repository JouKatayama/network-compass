import { expect, test, type Page } from "@playwright/test";

// The v7 screens that work in the browser alone (UI-08, 18, 19, 24, 28, 32) and the read-only
// administration screen (UI-36). Each one is checked on a phone: it opens, the draft is copied only
// after the person's own check, nothing is written to any server, and nothing runs off the side.

test.setTimeout(180_000);
test.use({
  permissions: ["clipboard-read", "clipboard-write"],
  viewport: { height: 900, width: 390 },
});

/** Every request that could write something. The draft screens must send none. */
function watchWrites(page: Page): string[] {
  const writes: string[] = [];
  page.on("request", (req) => {
    if (req.method() !== "GET" && req.method() !== "HEAD")
      writes.push(`${req.method()} ${req.url()}`);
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
          getComputedStyle(el).position !== "fixed"
        );
      })
      .slice(0, 3)
      .map((el) => `${el.tagName.toLowerCase()}.${el.className}`);
  });
  expect(wide, label).toEqual([]);
}

async function open(page: Page, path: string, heading: string) {
  await page.goto(path, { waitUntil: "domcontentloaded" });
  await expect(
    page.getByRole("heading", { level: 1, name: heading }),
  ).toBeVisible({ timeout: 90_000 });
}

async function copyAfterCheck(page: Page, check: RegExp, button: string) {
  const copy = page.getByRole("button", { name: button });
  await expect(copy).toBeDisabled();
  await page.getByRole("checkbox", { name: check }).check();
  await copy.click();
  await expect(page.getByRole("status")).toContainText("コピーしました");
  // The system clipboard may turn line breaks into CRLF; compare as LF.
  const text = await page.evaluate(() => navigator.clipboard.readText());
  return text.replace(/\r\n/g, "\n");
}

test("the message draft is copied only after the check, and sends nothing", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/collaboration/communication", "伝え方の下書き");
  await page.getByLabel("目的").fill("E2E-UI24 レビュー日程の共有");
  const text = await copyAfterCheck(
    page,
    /宛先と内容を自分で確かめました/,
    "下書きをコピー",
  );
  expect(text).toContain("E2E-UI24");
  await noSideways(page, "UI-24 at 390px");
  expect(writes).toEqual([]);
});

test("the AI output review needs the person's own explanation, and has no score", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/growth/review", "AI の出力の見直し");
  await page
    .getByTestId("review-point-evidence")
    .getByRole("radio", { name: "未解決" })
    .check();
  await page.getByLabel("私の説明").fill("E2E-UI18 手順の案として読んだ");
  const text = await copyAfterCheck(
    page,
    /宛先と内容を自分で確かめました/,
    "依頼をコピー",
  );
  expect(text).toContain("【まだ解決していない点】");
  await expect(page.getByRole("main")).not.toContainText(/%|スコア|信頼度/);
  await noSideways(page, "UI-18 at 390px");
  expect(writes).toEqual([]);
});

test("the work design keeps a formal decision with a person", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/team-design/work", "仕事の分け方の下書き");
  await expect(
    page
      .getByLabel("回答を確かめて送るの分け方")
      .locator("option[value=automation]"),
  ).toBeDisabled();
  const plan: Record<string, string> = {
    問い合わせの種類を分ける: "automation",
    受け付けたことを知らせる: "human_led",
    回答の下書きを作る: "ai_assisted",
    回答を確かめて送る: "human_final",
    月ごとに傾向をまとめる: "ai_assisted",
  };
  for (const [task, value] of Object.entries(plan))
    await page.getByLabel(`${task}の分け方`).selectOption(value);
  const text = await copyAfterCheck(
    page,
    /内容を自分で確かめました/,
    "下書きをコピー",
  );
  expect(text).toContain("【人の最終判断】\n・回答を確かめて送る");
  await noSideways(page, "UI-32 at 390px");
  expect(writes).toEqual([]);
});

test("the rule review needs a limited trial scope and changes nothing", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/team-improvement/rules", "ルールの見直しの下書き");
  await page
    .getByLabel("承認の流れの案")
    .fill("メンバー → チームリードの 2 段階");
  await page.getByLabel("変えたい理由（必須）").fill("E2E-UI28 待ちが長い");
  await expect(page.getByTestId("rule-missing")).toContainText("試す範囲");
  await page.getByRole("radio", { name: "サンプル案件 A のみ" }).check();
  const text = await copyAfterCheck(
    page,
    /内容を自分で確かめました/,
    "下書きをコピー",
  );
  expect(text).toContain("承認されるまで、今のルールのままです。");
  await noSideways(page, "UI-28 at 390px");
  expect(writes).toEqual([]);
});

test("the lead preparation asks to leave out private matters", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/collaboration/leadership", "リーダーの準備");
  await page.getByLabel("相手に聞きたいこと").fill("E2E-UI19 困っていること");
  const text = await copyAfterCheck(
    page,
    /私的な事情や評価を書いていない/,
    "下書きをコピー",
  );
  expect(text).toContain("E2E-UI19");
  await noSideways(page, "UI-19 at 390px");
  expect(writes).toEqual([]);
});

test("the collaboration page links the tools and holds Team Agreement back", async ({
  page,
}) => {
  await open(page, "/collaboration", "協働の進め方");
  await expect(page.getByTestId("collab-agreement")).toContainText(
    "承認を待っています",
  );
  await expect(
    page.getByTestId("collab-agreement").getByRole("link"),
  ).toHaveCount(0);
  await page
    .getByTestId("collab-rules")
    .getByRole("link", { name: "ルールの見直し" })
    .click();
  await expect(page).toHaveURL(/\/team-improvement\/rules$/);
  await noSideways(page, "UI-08 at 390px");
});

test("the administration screen reads settings and has nothing to switch", async ({
  page,
}) => {
  const writes = watchWrites(page);
  await open(page, "/admin", "環境と設定");
  await expect(page.getByTestId("admin-feature-tsteExtended")).toContainText(
    "NETWORK_COMPASS_TSTE_V3_SCENARIOS",
  );
  const main = page.getByRole("main");
  await expect(main.getByRole("checkbox")).toHaveCount(0);
  await expect(main.getByRole("button")).toHaveCount(0);
  for (const item of await page
    .getByTestId("admin-connections")
    .getByRole("listitem")
    .allTextContents())
    expect(item).toMatch(/^未接続/);
  await noSideways(page, "UI-36 at 390px");
  expect(writes).toEqual([]);
});
