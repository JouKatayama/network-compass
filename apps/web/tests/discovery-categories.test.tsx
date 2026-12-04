import { cleanup, render, screen } from "@testing-library/react";

import { DiscoveryCategories } from "../features/explore/discovery-categories";

afterEach(cleanup);

describe("Discovery — what can and cannot be searched", () => {
  it("lists people and public skills as available and says the rest is not built", () => {
    render(<DiscoveryCategories />);
    const rows = screen.getAllByTestId("discovery-category");
    const text = (name: string) =>
      rows.find((r) => r.textContent?.startsWith(name))?.textContent ?? "";
    expect(text("人")).toContain("できます");
    expect(text("公開スキル")).toContain("別の画面");
    for (const name of ["コミュニティ", "知識", "資産", "案件"])
      expect(text(name)).toContain("未実装");
    expect(text("資産")).toContain("承認されていない");
  });

  it("says the search covers public information only and has no popularity ordering", () => {
    const { container } = render(<DiscoveryCategories />);
    expect(container).toHaveTextContent("公開されている情報の範囲だけ");
    expect(container).toHaveTextContent("人気や閲覧数での並びは、ありません");
    expect(container.textContent).not.toMatch(/%|％/);
  });

  it("links public skills to Scout", () => {
    render(<DiscoveryCategories />);
    expect(screen.getByRole("link")).toHaveAttribute("href", "/scout");
  });
});
