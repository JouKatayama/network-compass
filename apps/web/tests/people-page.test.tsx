import type { ReactElement } from "react";

import PeoplePage from "../app/people/page";

vi.mock("../features/explore/explore-view", () => ({
  ExploreView: () => null,
}));

const ORG = "0e1c1c9e-5a58-4b4f-8d38-3a1f6f2c9a11";

async function opened(organizationId?: string | string[]) {
  const element = (await PeoplePage({
    searchParams: Promise.resolve(
      organizationId === undefined ? {} : { organizationId },
    ),
  })) as ReactElement<{ initialOrganizationId: string | null }>;
  return element.props.initialOrganizationId;
}

describe("the people page — the organisation it is opened with", () => {
  it("passes a well-formed id on", async () => {
    expect(await opened(ORG)).toBe(ORG);
    expect(await opened(ORG.toUpperCase())).toBe(ORG.toUpperCase());
  });

  it("uses the first of several", async () => {
    expect(await opened([ORG, "not-an-id"])).toBe(ORG);
  });

  it("opens with no filter when there is none", async () => {
    expect(await opened()).toBeNull();
    expect(await opened("")).toBeNull();
  });

  it.each([
    "not-an-id",
    "0e1c1c9e-5a58-4b4f-8d38-3a1f6f2c9a1",
    `${ORG}&skillId=x`,
    `${ORG} `,
    "<script>alert(1)</script>",
    "../../etc/passwd",
  ])("ignores %s instead of passing it on", async (value) => {
    expect(await opened(value)).toBeNull();
  });
});
