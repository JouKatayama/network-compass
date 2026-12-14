import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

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
  unresolvedConditions: [],
};

function view(
  request: Partial<JudgmentRequest> = {},
  flags: Partial<Omit<RequestView, "request">> = {},
): RequestView {
  return {
    canReview: false,
    disclaimer: "合成データ・Shadow Mode。",
    isMine: true,
    overdue: false,
    request: {
      classification: L3,
      dataClass: "synthetic",
      decisionType: "verification_scope_change",
      dueAt: "2026-11-20T09:00:00Z",
      mode: "shadow",
      options: [],
      projectRef: "project-demo-a",
      question: "検証対象にデータセットBを追加するか",
      requestId: "jdg-1",
      requesterRef: "demo-member",
      reviewNote: null,
      revision: 1,
      riskFlags: [],
      sourceRefs: [],
      status: "pending_review",
      taskRef: "task-02",
      ...request,
    },
    sources: [],
    viaDelegation: null,
    ...flags,
  };
}

function world(
  current: RequestView | null,
  extra: Record<string, unknown> = {},
) {
  return mockFetch({
    "/api/dfi/features": { analytics: false, dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/requests/jdg-1/history": { events: [] },
    "/api/dfi/requests/jdg-1": current,
    "/api/dfi/requests": { requests: current ? [current] : [] },
    "/api/people/me": new Response("{}", { status: 404 }),
    ...extra,
  });
}

const open = async () => {
  fireEvent.click(
    await screen.findByRole("button", { name: /検証対象にデータセットB/ }),
  );
  return screen.findByRole("region", { name: "依頼の詳細" });
};

describe("The Brief's purpose and impact (ADR-021 S-1)", () => {
  it("shows what the requester wrote, and 情報未確認 only for what they left out", async () => {
    world(view({ purpose: "検証の抜けを減らす", impactIfUndecided: null }));
    renderWithClient(<DfiWorkspace />);
    const detail = await open();
    expect(within(detail).getByText("検証の抜けを減らす")).toBeVisible();
    expect(within(detail).getAllByText("情報未確認")).toHaveLength(1);
    cleanup();
    world(
      view({ impactIfUndecided: "来週の検証が止まる", purpose: undefined }),
    );
    renderWithClient(<DfiWorkspace />);
    const other = await open();
    expect(within(other).getByText("来週の検証が止まる")).toBeVisible();
    expect(within(other).getAllByText("情報未確認")).toHaveLength(1);
  });

  it("sends the two fields trimmed, and leaves out the ones that are blank", async () => {
    window.sessionStorage.setItem("dfi-role", "member");
    const draft = view({ classification: null, status: "draft" });
    const fetchMock = world(null, {
      "/api/dfi/requests": (init?: RequestInit) =>
        init?.method === "POST" ? draft : { requests: [] },
      "/api/dfi/requests/jdg-1": draft,
    });
    renderWithClient(<DfiWorkspace />);
    fireEvent.change(await screen.findByLabelText("判断してほしいこと"), {
      target: { value: "検証対象を追加するか" },
    });
    fireEvent.change(screen.getByLabelText("目的"), {
      target: { value: "  検証の抜けを減らす  " },
    });
    fireEvent.change(screen.getByLabelText("判断しない場合の影響"), {
      target: { value: "   " },
    });
    fireEvent.click(screen.getByRole("button", { name: "下書きとして作る" }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([, i]) => i?.method === "POST");
      expect(post).toBeDefined();
      const body = JSON.parse(String(post![1]!.body));
      expect(body.purpose).toBe("検証の抜けを減らす");
      expect(body).not.toHaveProperty("impactIfUndecided");
      expect(body).not.toHaveProperty("recommendedOption");
    });
  });

  it("says who can see the two fields and that they are not copied anywhere else", async () => {
    window.sessionStorage.setItem("dfi-role", "member");
    world(null);
    renderWithClient(<DfiWorkspace />);
    expect(
      await screen.findByText(/依頼者と、依頼を読める審査者だけに見えます/),
    ).toBeVisible();
    expect(screen.getByText(/履歴・監査・集計には写しません/)).toBeVisible();
    expect(screen.getByLabelText("目的")).toHaveAttribute("maxLength", "500");
    expect(screen.getByLabelText("判断しない場合の影響")).toHaveAttribute(
      "maxLength",
      "500",
    );
  });

  it("carries the fields into the answer to a request for information, and sends them back", async () => {
    window.sessionStorage.setItem("dfi-role", "member");
    const asked = view({
      impactIfUndecided: "来週の検証が止まる",
      purpose: "検証の抜けを減らす",
      status: "needs_information",
    });
    const fetchMock = world(asked, {
      "/api/dfi/requests/jdg-1/resubmit": view({ revision: 2 }),
    });
    renderWithClient(<DfiWorkspace />);
    const detail = await open();
    fireEvent.click(
      within(detail).getByRole("button", { name: "情報を足して再提出する" }),
    );
    expect(within(detail).getAllByLabelText("目的")[0]).toHaveValue(
      "検証の抜けを減らす",
    );
    fireEvent.click(
      within(detail).getByRole("button", { name: "修正して再提出する" }),
    );
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([u]) =>
        String(u).endsWith("/resubmit"),
      );
      expect(post).toBeDefined();
      const body = JSON.parse(String(post![1]!.body));
      expect(body.purpose).toBe("検証の抜けを減らす");
      expect(body.impactIfUndecided).toBe("来週の検証が止まる");
    });
  });
});
