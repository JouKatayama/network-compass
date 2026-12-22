import { cleanup, screen } from "@testing-library/react";

import { DiscoveryCategories } from "../features/explore/discovery-categories";
import { mockFetch, renderWithClient } from "./tste-helpers";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(tci: boolean | "error") {
  mockFetch({
    "/api/tci/features":
      tci === "error" ? new Response("{}", { status: 500 }) : { tci },
  });
  return renderWithClient(<DiscoveryCategories />);
}

const row = (name: string) =>
  screen
    .getAllByTestId("discovery-category")
    .find((r) => r.textContent?.startsWith(name));

describe("Discovery — what can and cannot be searched", () => {
  it("lists people and public skills as available and says the rest is not built", () => {
    open(false);
    expect(row("人")).toHaveTextContent("できます");
    expect(row("公開スキル")).toHaveTextContent("別の画面");
    for (const name of ["コミュニティ", "知識", "案件"])
      expect(row(name)).toHaveTextContent("未実装");
  });

  it("links assets to the asset library where Team Context is on", async () => {
    open(true);
    const link = await screen.findByRole("link", {
      name: /参加している案件で再利用できる資産だけ/,
    });
    expect(link).toHaveAttribute("href", "/tci/assets");
    expect(row("資産")).toHaveTextContent("別の画面");
    expect(row("資産")).not.toHaveTextContent("未実装");
  });

  it.each([false, "error"] as const)(
    "says assets are off and gives no link where Team Context is off (%s)",
    async (tci) => {
      open(tci);
      expect(
        await screen.findByText(/この環境では有効になっていません/),
      ).toBeInTheDocument();
      expect(row("資産")).toHaveTextContent("この環境では無効");
      expect(screen.getAllByRole("link")).toHaveLength(1);
    },
  );

  it("says the search covers public information only and has no popularity ordering", () => {
    const { container } = open(true);
    expect(container).toHaveTextContent("公開されている情報の範囲だけ");
    expect(container).toHaveTextContent("人気や閲覧数での並びは、ありません");
    expect(container.textContent).not.toMatch(/%|％/);
  });

  it("links public skills to Scout", () => {
    open(false);
    expect(screen.getByRole("link")).toHaveAttribute("href", "/scout");
  });
});
