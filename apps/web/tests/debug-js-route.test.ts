// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as page from "../app/api/debug-js/route";
import * as script from "../app/api/debug-js/script/route";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("the JS diagnostic page", () => {
  it("is served while developing", async () => {
    vi.stubEnv("NODE_ENV", "development");
    expect((await page.GET()).status).toBe(200);
    expect((await script.GET()).status).toBe(200);
  });

  it("does not exist in production", async () => {
    vi.stubEnv("NODE_ENV", "production");
    for (const res of [await page.GET(), await script.GET()]) {
      expect(res.status).toBe(404);
      expect(await res.json()).toEqual({ error: { code: "NOT_FOUND" } });
    }
  });
});
