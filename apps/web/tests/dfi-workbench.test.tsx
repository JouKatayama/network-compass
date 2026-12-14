import { cleanup, fireEvent, screen, within } from "@testing-library/react";

import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import type {
  Classification,
  JudgmentRequest,
  RequestView,
} from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

const L3: Classification = {
  escalationOwnerRole: "sponsor",
  ownerRole: "pl",
  policyRuleId: "synthetic-policy-l3-01",
  policyVersion: "dfi-policy-v1",
  proposedLevel: "l3",
  reasonCodes: [],
  reviewRequired: true,
  state: "classified",
  unresolvedConditions: ["利用条件を確認すること"],
};

function view(request: Partial<JudgmentRequest> = {}): RequestView {
  return {
    canReview: true,
    disclaimer: "合成データ・Shadow Mode。",
    isMine: false,
    overdue: false,
    request: {
      classification: L3,
      dataClass: "synthetic",
      decisionType: "verification_scope_change",
      dueAt: "2026-11-20T09:00:00Z",
      mode: "shadow",
      options: ["追加する", "見送る", "別の方法で確かめる"],
      projectRef: "project-demo-a",
      question: "検証対象にデータセットBを追加するか",
      requestId: "jdg-1",
      requesterRef: "demo-member",
      reviewNote: null,
      revision: 1,
      riskFlags: ["contract"],
      sourceRefs: [],
      status: "pending_review",
      taskRef: "task-02",
      ...request,
    },
    sources: [{ sourceId: "src-demo-procedure", title: "検証手順書（合成）" }],
    viaDelegation: null,
  };
}

function world(current: RequestView) {
  return mockFetch({
    "/api/dfi/features": { analytics: false, dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/requests/jdg-1/history": { events: [] },
    "/api/dfi/requests/jdg-1": current,
    "/api/dfi/requests": { requests: [current] },
    "/api/people/me": new Response("{}", { status: 404 }),
  });
}

async function open() {
  window.sessionStorage.setItem("dfi-role", "pl");
  renderWithClient(<DfiWorkspace />);
  fireEvent.click(
    await screen.findByRole("button", { name: /検証対象にデータセットB/ }),
  );
  return screen.findByRole("region", { name: "依頼の詳細" });
}

describe("The Decision Flow workbench (UI-03 layout)", () => {
  it("keeps the inbox and the Brief in two separate areas, and asks for a choice before showing a Brief", async () => {
    world(view());
    window.sessionStorage.setItem("dfi-role", "pl");
    const { container } = renderWithClient(<DfiWorkspace />);
    await screen.findByRole("button", { name: /検証対象にデータセットB/ });
    const inbox = container.querySelector(".dfi-bench-inbox") as HTMLElement;
    const brief = container.querySelector(".dfi-bench-brief") as HTMLElement;
    expect(inbox).toContainElement(
      screen.getByRole("heading", { name: /依頼の一覧（受信箱）/ }),
    );
    expect(brief).toHaveTextContent("左の受信箱から依頼を選ぶと");
    expect(screen.queryByRole("region", { name: "依頼の詳細" })).toBeNull();
    fireEvent.click(
      screen.getByRole("button", { name: /検証対象にデータセットB/ }),
    );
    const detail = await screen.findByRole("region", { name: "依頼の詳細" });
    expect(brief).toContainElement(detail);
    expect(inbox).not.toContainElement(detail);
  });

  it("shows the level of each request in the inbox, and 要確認 where the policy is unsettled", async () => {
    world(view());
    window.sessionStorage.setItem("dfi-role", "pl");
    renderWithClient(<DfiWorkspace />);
    expect(await screen.findByTestId("dfi-inbox-level")).toHaveTextContent(
      "L3",
    );
    cleanup();
    world(
      view({
        classification: {
          ...L3,
          proposedLevel: null,
          state: "needs_policy_review",
        },
      }),
    );
    renderWithClient(<DfiWorkspace />);
    expect(await screen.findByTestId("dfi-inbox-level")).toHaveTextContent(
      "要確認",
    );
  });

  it("groups the Brief into what to decide, options and evidence, risk and deadline, level and authority, in that order", async () => {
    world(view());
    const detail = await open();
    const headings = within(detail)
      .getAllByRole("heading", { level: 4 })
      .map((h) => h.textContent);
    expect(headings).toEqual([
      "何を判断するか",
      "選択肢と根拠",
      "リスクと期限",
      "段階と権限",
    ]);
  });

  it("writes 情報未確認 for the purpose and for what happens if nobody decides, because nothing records them", async () => {
    world(view());
    const detail = await open();
    const unconfirmed = within(detail).getAllByText("情報未確認");
    expect(unconfirmed).toHaveLength(2);
    expect(within(detail).getByText("目的")).toBeVisible();
    expect(within(detail).getByText("判断しない場合の影響")).toBeVisible();
  });

  it("lists the options as equals and says no option is recommended", async () => {
    world(view());
    const detail = await open();
    expect(
      within(detail)
        .getAllByRole("listitem")
        .map((l) => l.textContent),
    ).toEqual(
      expect.arrayContaining(["追加する", "見送る", "別の方法で確かめる"]),
    );
    expect(within(detail).getByText(/同格に並べています/)).toBeVisible();
    expect(within(detail).queryByText(/推奨案|おすすめ|AI の要約/)).toBeNull();
  });

  it("keeps the evidence, the risk, the deadline and the authority in the Brief", async () => {
    world(view());
    const detail = await open();
    expect(within(detail).getByText("検証手順書（合成）")).toBeVisible();
    expect(within(detail).getByText("契約")).toBeVisible();
    expect(within(detail).getByText(/L3 リードの判断/)).toBeVisible();
    expect(within(detail).getByText(/担当: PL/)).toBeVisible();
    expect(within(detail).getByText(/次の担当: スポンサー/)).toBeVisible();
  });

  it("shows no score, percentage or bar in the inbox or the Brief", async () => {
    world(view());
    await open();
    for (const area of [".dfi-bench-inbox", ".dfi-bench-brief"]) {
      const text = document.querySelector(area)?.textContent ?? "";
      expect(text, area).not.toMatch(/%|％|スコア|順位|緊急度/);
      expect(
        document.querySelector(
          `${area} [role='progressbar'], ${area} meter, ${area} progress`,
        ),
      ).toBeNull();
    }
  });
});
