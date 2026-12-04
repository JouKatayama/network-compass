// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as investment from "../app/api/recommendations/investment/route";
import * as blended from "../app/api/recommendations/route";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stub() {
  const fn = vi.fn(async () => new Response('{"items":[]}', { status: 200 }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

const upstream = (fn: ReturnType<typeof stub>) =>
  (fn.mock.calls[0] as unknown as [string])[0];

const ask = (
  route: { GET: (r: Request) => Promise<Response> },
  query: string,
) =>
  route.GET(new Request(`http://localhost:3100/api/recommendations${query}`));

describe("the recommendations proxy passes on a limit of 1 to 6 and nothing else", () => {
  it.each(["1", "3", "6"])("forwards limit=%s", async (n) => {
    const fn = stub();
    await ask(blended, `?limit=${n}`);
    expect(upstream(fn)).toMatch(
      new RegExp(`/api/v1/me/recommendations\\?limit=${n}$`),
    );
  });

  it("forwards no query when there is no limit, so the default stays three", async () => {
    const fn = stub();
    await ask(blended, "");
    expect(upstream(fn)).toMatch(/\/api\/v1\/me\/recommendations$/);
  });

  it.each(["0", "7", "-1", "abc", "", "3&type=investment", "1e1", "03", "3 "])(
    "drops %j instead of passing it on",
    async (value) => {
      const fn = stub();
      await ask(blended, `?limit=${encodeURIComponent(value)}`);
      expect(upstream(fn)).toMatch(/\/api\/v1\/me\/recommendations$/);
    },
  );

  it("never forwards any other parameter", async () => {
    const fn = stub();
    await ask(blended, "?type=investment&limit=2&personId=x");
    expect(upstream(fn)).toMatch(/\/api\/v1\/me\/recommendations\?limit=2$/);
  });

  it("keeps the investment route on investment, with the same limit rule", async () => {
    const fn = stub();
    await ask(investment, "?limit=4");
    expect(upstream(fn)).toMatch(
      /me\/recommendations\?type=investment&limit=4$/,
    );
    const other = stub();
    await ask(investment, "?limit=99");
    expect(upstream(other)).toMatch(/me\/recommendations\?type=investment$/);
  });
});
