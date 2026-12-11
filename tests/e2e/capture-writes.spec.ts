// This file WRITES to the database (it records an interaction with a dormant person, who then
// becomes "reconnected"), so it changes what the home screen recommends afterwards. Run it last,
// or reset the demo data first (`make demo-reset-host`). One serial group, so the order inside holds.
import { expect, test } from "@playwright/test";

import { networkFixture } from "../../apps/web/tests/network-fixture";

test.describe.configure({ mode: "serial" });

test("P001 records a retry-safe coffee with dormant P018 and sees RECONNECTED", async ({
  page,
}) => {
  const captureBodies: Array<Record<string, unknown>> = [];
  let captureAttempts = 0;
  await page.route("**/api/interactions", async (route) => {
    captureAttempts += 1;
    captureBodies.push(
      route.request().postDataJSON() as Record<string, unknown>,
    );
    if (captureAttempts === 1) {
      await route.fulfill({
        body: JSON.stringify({
          error: {
            code: "NETWORK_UNAVAILABLE",
            message: "private upstream detail must not be rendered",
            requestId: "req_nc011_retry",
          },
        }),
        contentType: "application/json",
        status: 502,
      });
      return;
    }
    await route.continue();
  });

  await page.goto("/network");
  const search = page.getByRole("combobox", { name: "人を検索" });
  await search.fill("Shimizu");
  await page.getByRole("option", { name: /Shimizu Emi/ }).click();
  await expect(
    page.getByRole("heading", { level: 2, name: "Shimizu Emi" }),
  ).toBeVisible();
  const coffeeTimelineCountBefore = await page
    .getByText("コーヒーを飲みながら話しました")
    .count();
  await page.getByRole("button", { name: /接点を記録/ }).click();
  await page.getByRole("radio", { name: "コーヒー" }).focus();
  await page.keyboard.press("Space");
  await page.getByRole("radio", { name: "しっかり" }).focus();
  await page.keyboard.press("Space");
  await page.getByRole("button", { name: "この接点を保存" }).click();

  const safeError = page
    .getByRole("alert")
    .filter({ hasText: "保存できませんでした" });
  await expect(safeError).toContainText("保存できませんでした");
  await expect(safeError).not.toContainText(
    "private upstream detail must not be rendered",
  );
  await expect(page.getByRole("radio", { name: "コーヒー" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "しっかり" })).toBeChecked();

  await page.getByRole("button", { name: "この接点を保存" }).click();
  await expect(page.locator(".relationship-badge").first()).toHaveText(
    "再びつながった関係",
  );
  await expect(page.locator(".timeline-list")).toContainText(
    "コーヒーを飲みながら話しました",
  );
  await expect(page.getByRole("dialog", { name: /Shimizu Emi/ })).toBeFocused();
  await expect(page.getByTestId("network-graph-canvas")).toBeVisible();

  expect(captureBodies).toHaveLength(2);
  expect(captureBodies[1]).toEqual(captureBodies[0]);
  expect(captureBodies[0]).toMatchObject({
    durationBucket: "MEDIUM",
    type: "COFFEE",
  });
  expect(captureBodies[0]).not.toHaveProperty("confidence");
  expect(captureBodies[0]).not.toHaveProperty("relationshipState");

  const replay = await page.request.post("/api/interactions", {
    data: captureBodies[0],
    headers: { origin: new URL(page.url()).origin },
  });
  expect(replay.status()).toBe(200);
  await expect(replay.json()).resolves.toMatchObject({
    interactionId: expect.any(String),
    replayed: true,
  });
  await expect(page.getByText("コーヒーを飲みながら話しました")).toHaveCount(
    coffeeTimelineCountBefore + 1,
  );
});
