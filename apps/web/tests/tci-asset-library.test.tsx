import { cleanup, fireEvent, screen, within } from "@testing-library/react";

import {
  AGENT_NOTE,
  AssetLibraryView,
  NO_FILE_REASON,
  kindCounts,
} from "../features/tci/asset-library";
import type { AssetLibrary, LibraryAsset } from "../lib/api/tci";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tci/assets",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function asset(
  id: string,
  kind: LibraryAsset["kind"],
  extra: Partial<LibraryAsset> = {},
): LibraryAsset {
  return {
    assetId: id,
    evidence: {
      sourceRef: `src-${id}`,
      title: `資産台帳: ${id}`,
      updatedAt: "2026-10-01",
      version: "3",
    },
    expiresAt: null,
    itemLabel: { agent: "Agent", document: "資料", template: "テンプレート" }[
      kind
    ],
    kind,
    name: `名前 ${id}`,
    permissionScope: "project_members",
    projectId: "project-demo-a",
    projectName: "AI 設計プロジェクト（架空）",
    reuseStatus: "permitted",
    ...extra,
  };
}

const ITEMS = [
  asset("a-doc", "document", { expiresAt: "2026-12-31" }),
  asset("a-tpl-1", "template"),
  asset("a-tpl-2", "template"),
  asset("a-agent", "agent"),
];

function library(items: LibraryAsset[] = ITEMS): AssetLibrary {
  return {
    asOf: "2026-11-01",
    dataClass: "synthetic",
    disclaimer: "合成データです。",
    items,
    mode: "shadow",
    policyVersion: "tci-policy-v1",
  };
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

async function open(lib: AssetLibrary = library(), on = true) {
  const fetchMock = mockFetch({
    "/api/tci/features": { tci: on },
    "/api/tci/me/assets": lib,
  });
  renderWithClient(<AssetLibraryView />);
  return fetchMock;
}

describe("AssetLibraryView — only when Team Context is on", () => {
  it("says so and asks for no assets when it is off", async () => {
    const fetchMock = await open(library(), false);
    expect(
      await screen.findByText(/まだ有効になっていません/),
    ).toBeInTheDocument();
    expect(asked(fetchMock).some((u) => u.includes("/me/assets"))).toBe(false);
  });
});

describe("AssetLibraryView — what is shown", () => {
  it("lists every asset the server returned, in its order, once", async () => {
    await open();
    const cards = await screen.findAllByTestId("tci-asset");
    expect(
      cards.map((c) => within(c).getByRole("heading").textContent),
    ).toEqual(ITEMS.map((a) => a.name));
  });

  it("shows version, expiry and source, and the owner as not confirmed", async () => {
    await open();
    const [first, second] = await screen.findAllByTestId("tci-asset");
    expect(first).toHaveTextContent("版 3・更新 2026-10-01");
    expect(within(first!).getByTestId("tci-asset-expiry")).toHaveTextContent(
      "2026-12-31 まで",
    );
    expect(within(second!).getByTestId("tci-asset-expiry")).toHaveTextContent(
      "期限の定めなし",
    );
    expect(first).toHaveTextContent("資産台帳: a-doc");
    for (const owner of screen.getAllByTestId("tci-asset-owner")) {
      expect(owner).toHaveTextContent("情報未確認");
    }
  });

  it("keeps the download off and says why on every card", async () => {
    await open();
    const cards = await screen.findAllByTestId("tci-asset");
    for (const card of cards) {
      const button = within(card).getByRole("button", { name: "ダウンロード" });
      expect(button).toBeDisabled();
      expect(button).toHaveAccessibleDescription(NO_FILE_REASON);
    }
  });

  it("notes, on an Agent only, that it does not stand in for a person", async () => {
    await open();
    const notes = await screen.findAllByTestId("tci-asset-agent-note");
    expect(notes).toHaveLength(1);
    expect(notes[0]).toHaveTextContent(AGENT_NOTE);
    expect(notes[0]!.closest("[data-testid='tci-asset']")).toHaveTextContent(
      "名前 a-agent",
    );
  });

  it("shows no use count, favourite, popularity or rank", async () => {
    await open();
    await screen.findAllByTestId("tci-asset");
    const text = document.body.textContent ?? "";
    for (const word of [
      "人気",
      "お気に入り",
      "利用回数",
      "ランキング",
      "%",
      "推奨",
    ]) {
      expect(text).not.toContain(word);
    }
  });

  it("says plainly when there is nothing to reuse", async () => {
    await open(library([]));
    expect(await screen.findByTestId("tci-asset-empty")).toBeInTheDocument();
    expect(screen.queryAllByTestId("tci-asset")).toHaveLength(0);
    expect(screen.getByTestId("tci-asset-filter-all")).toHaveTextContent(
      "すべて（0）",
    );
  });

  it("explains the error without server detail", async () => {
    mockFetch({
      "/api/tci/features": { tci: true },
      "/api/tci/me/assets": new Response(
        JSON.stringify({ error: { code: "X", detail: "secret" } }),
        { status: 401 },
      ),
    });
    renderWithClient(<AssetLibraryView />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("操作者IDを指定してください。");
    expect(alert).not.toHaveTextContent("secret");
  });
});

describe("AssetLibraryView — the kind filter", () => {
  it("counts only what is listed, kind by kind", () => {
    expect(kindCounts(ITEMS)).toEqual({
      agent: 1,
      all: 4,
      document: 1,
      template: 2,
    });
    expect(kindCounts([])).toEqual({
      agent: 0,
      all: 0,
      document: 0,
      template: 0,
    });
  });

  it("shows the counts on the buttons and narrows the list to one kind", async () => {
    await open();
    await screen.findAllByTestId("tci-asset");
    expect(screen.getByTestId("tci-asset-filter-all")).toHaveTextContent(
      "すべて（4）",
    );
    expect(screen.getByTestId("tci-asset-filter-template")).toHaveTextContent(
      "テンプレート（2）",
    );
    fireEvent.click(screen.getByTestId("tci-asset-filter-template"));
    expect(screen.getByTestId("tci-asset-filter-template")).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByTestId("tci-asset-filter-all")).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(
      screen
        .getAllByTestId("tci-asset")
        .map((c) => within(c).getByRole("heading").textContent),
    ).toEqual(["名前 a-tpl-1", "名前 a-tpl-2"]);
    fireEvent.click(screen.getByTestId("tci-asset-filter-all"));
    expect(screen.getAllByTestId("tci-asset")).toHaveLength(4);
  });

  it("says so when a kind has nothing", async () => {
    await open(library([asset("only-doc", "document")]));
    await screen.findAllByTestId("tci-asset");
    fireEvent.click(screen.getByTestId("tci-asset-filter-agent"));
    expect(screen.getByTestId("tci-asset-empty-kind")).toBeInTheDocument();
    expect(screen.queryAllByTestId("tci-asset")).toHaveLength(0);
  });
});
