import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import { STATUS_PRESENTATION } from "../features/dfi/labels";
import type {
  Classification,
  JudgmentRequest,
  RequestView,
} from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

const search = vi.hoisted(() => ({ value: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => search.value,
}));

const DISCLAIMER =
  "合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。";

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

function view(
  request: Partial<JudgmentRequest> = {},
  flags: Partial<Omit<RequestView, "request">> = {},
): RequestView {
  return {
    canReview: false,
    disclaimer: DISCLAIMER,
    isMine: false,
    overdue: false,
    sources: [],
    viaDelegation: null,
    request: {
      classification: L3,
      dataClass: "synthetic",
      decisionType: "verification_scope_change",
      dueAt: "2026-11-20T09:00:00Z",
      mode: "shadow",
      projectRef: "project-demo-a",
      question: "検証対象にデータセットBを追加するか",
      requestId: "jdg-1",
      requesterRef: "demo-member",
      reviewNote: null,
      revision: 1,
      options: [],
      riskFlags: [],
      sourceRefs: [],
      status: "pending_review",
      taskRef: "task-02",
      ...request,
    },
    ...flags,
  };
}

function setIdentity(role: string, actor = "") {
  window.sessionStorage.setItem("dfi-role", role);
  window.sessionStorage.setItem("dfi-actor", actor);
}

function routes(
  current: RequestView | null,
  extra: Record<string, unknown> = {},
) {
  return {
    "/api/dfi/features": { dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/requests/jdg-1/history": { events: [] },
    "/api/dfi/requests/jdg-1": current,
    "/api/dfi/requests": { requests: current ? [current] : [] },
    "/api/people/me": new Response("{}", { status: 404 }),
    ...extra,
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  search.value = new URLSearchParams();
});

async function openDetail(label = /検証対象にデータセットB/) {
  fireEvent.click(await screen.findByRole("button", { name: label }));
  return screen.findByRole("region", { name: "依頼の詳細" });
}

describe("DfiWorkspace", () => {
  it("shows only a notice when this deployment has not turned the flow on", async () => {
    mockFetch({
      "/api/dfi/features": { dfi: false },
      "/api/people/me": new Response("{}", { status: 404 }),
    });
    renderWithClient(<DfiWorkspace />);
    expect(
      await screen.findByText(/まだ有効になっていません/),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "下書きとして作る" }),
    ).toBeNull();
  });

  it("opens the request a link names, as a work card's link does (FR-DFI-06.8)", async () => {
    search.value = new URLSearchParams("request=jdg-1");
    mockFetch(routes(view()));
    renderWithClient(<DfiWorkspace />);
    const detail = await screen.findByRole("region", { name: "依頼の詳細" });
    expect(detail).toHaveTextContent("検証対象にデータセットBを追加するか");
  });

  it("warns, without refusing, when the deadline has already passed (FR-DFI-01.8)", async () => {
    mockFetch(routes(null));
    renderWithClient(<DfiWorkspace />);
    const due = await screen.findByLabelText("期限");
    expect(screen.queryByTestId("dfi-past-due")).toBeNull();
    fireEvent.change(due, { target: { value: "2020-01-01T09:00" } });
    expect(screen.getByTestId("dfi-past-due")).toHaveTextContent(
      "この期限は、もう過ぎています",
    );
    fireEvent.change(due, { target: { value: "2099-01-01T09:00" } });
    expect(screen.queryByTestId("dfi-past-due")).toBeNull();
  });

  it("says in the header that it is Shadow Mode and synthetic, and never offers approval", async () => {
    mockFetch(routes(view({}, { isMine: true })));
    renderWithClient(<DfiWorkspace />);
    expect(await screen.findByText("Shadow Mode")).toBeInTheDocument();
    expect(screen.getByText("合成データ")).toBeInTheDocument();
    expect(
      await screen.findByText(/正式な承認ではありません/, { selector: "p" }),
    ).toBeInTheDocument();
    for (const presentation of Object.values(STATUS_PRESENTATION)) {
      expect(presentation.label).not.toMatch(/承認(済|された|しました)/);
    }
  });

  it("creates a draft with an ISO deadline and then shows it", async () => {
    const draft = view(
      { status: "draft", classification: null },
      { isMine: true },
    );
    const fetchMock = mockFetch(
      routes(null, {
        "/api/dfi/requests": (init?: RequestInit) =>
          init?.method === "POST" ? draft : { requests: [] },
        "/api/dfi/requests/jdg-1": draft,
      }),
    );
    renderWithClient(<DfiWorkspace />);
    const create = await screen.findByRole("button", {
      name: "下書きとして作る",
    });
    expect(create).toBeDisabled();
    fireEvent.change(screen.getByLabelText("判断してほしいこと"), {
      target: { value: "検証対象を追加するか" },
    });
    expect(create).toBeEnabled();
    fireEvent.click(create);
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([, init]) => init?.method === "POST",
      );
      expect(post).toBeDefined();
      const body = JSON.parse(String(post![1]!.body));
      expect(body.question).toBe("検証対象を追加するか");
      expect(body.projectRef).toBe("project-demo-a");
      expect(body.dueAt).toMatch(/Z$/);
    });
    expect(await screen.findByText("下書き")).toBeInTheDocument();
  });

  it("sends the role and actor with every request", async () => {
    setIdentity("pl", "pl-yamada");
    const fetchMock = mockFetch(routes(null));
    renderWithClient(<DfiWorkspace />);
    await screen.findByText("いま見られる依頼はありません。");
    const calls = fetchMock.mock.calls.filter(
      ([url]) => String(url) === "/api/dfi/requests",
    );
    expect(calls.length).toBeGreaterThan(0);
    for (const [, init] of calls) {
      const headers = init?.headers as Record<string, string>;
      expect(headers["X-DFI-Role"]).toBe("pl");
      expect(headers["X-DFI-Actor"]).toBe("pl-yamada");
    }
  });
});

describe("a reviewer", () => {
  it("records an agreement against the revision they looked at", async () => {
    setIdentity("pl", "pl-yamada");
    const fetchMock = mockFetch(
      routes(view({}, { canReview: true }), {
        "/api/dfi/requests/jdg-1/record-agreement": view({
          status: "agreed_on_record",
        }),
      }),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(
      screen.getByText(
        /正式な承認ではなく、ほかのシステムへは何も送られません/,
      ),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "合意を記録する" }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/record-agreement"),
      );
      expect(JSON.parse(String(post![1]!.body))).toEqual({
        expectedRevision: 1,
      });
    });
  });

  it("still sees the outcome after the request has left their view", async () => {
    setIdentity("pl", "pl-yamada");
    let recorded = false;
    mockFetch(
      routes(view({}, { canReview: true }), {
        "/api/dfi/requests/jdg-1/record-agreement": () => {
          recorded = true;
          return view({ status: "agreed_on_record" });
        },
        // As soon as it is agreed the server no longer shows it to a reviewer.
        "/api/dfi/requests/jdg-1": () =>
          recorded
            ? new Response(
                JSON.stringify({ error: { code: "DFI_REQUEST_NOT_FOUND" } }),
                {
                  status: 404,
                },
              )
            : view({}, { canReview: true }),
        "/api/dfi/requests/jdg-1/history": () =>
          new Response(
            JSON.stringify({ error: { code: "DFI_REQUEST_NOT_FOUND" } }),
            {
              status: 404,
            },
          ),
        "/api/dfi/requests": () => ({
          requests: recorded ? [] : [view({}, { canReview: true })],
        }),
      }),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    fireEvent.click(screen.getByRole("button", { name: "合意を記録する" }));
    expect(await screen.findByText(/操作を記録しました/)).toBeInTheDocument();
    expect(screen.getAllByText("合意を記録済み").length).toBeGreaterThan(0);
    expect(screen.queryByText("その依頼は見つかりませんでした。")).toBeNull();
    expect(screen.queryByRole("button", { name: "合意を記録する" })).toBeNull();
  });

  it("cannot decline or ask for information without a reason", async () => {
    setIdentity("pl", "pl-yamada");
    const fetchMock = mockFetch(
      routes(view({}, { canReview: true }), {
        "/api/dfi/requests/jdg-1/record-decline": view({
          status: "declined_on_record",
        }),
      }),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    const decline = screen.getByRole("button", { name: "見送りを記録する" });
    const ask = screen.getByRole("button", { name: "情報を依頼する" });
    expect(decline).toBeDisabled();
    expect(ask).toBeDisabled();
    fireEvent.change(screen.getByLabelText("理由・コメント"), {
      target: { value: "範囲が広すぎる" },
    });
    expect(decline).toBeEnabled();
    fireEvent.click(decline);
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/record-decline"),
      );
      expect(JSON.parse(String(post![1]!.body))).toEqual({
        expectedRevision: 1,
        reason: "範囲が広すぎる",
      });
    });
  });

  it("is told plainly when the request changed under them", async () => {
    setIdentity("pl", "pl-yamada");
    mockFetch(
      routes(view({}, { canReview: true }), {
        "/api/dfi/requests/jdg-1/record-agreement": new Response(
          JSON.stringify({ error: { code: "DFI_REQUEST_REVISED" } }),
          { status: 409 },
        ),
      }),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    fireEvent.click(screen.getByRole("button", { name: "合意を記録する" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "依頼が更新されました",
    );
  });

  it("does not see the requester's other controls", async () => {
    setIdentity("pl", "pl-yamada");
    mockFetch(routes(view({}, { canReview: true })));
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.queryByRole("button", { name: "取り下げる" })).toBeNull();
    expect(screen.queryByRole("button", { name: "提出する" })).toBeNull();
  });
});

describe("a requester", () => {
  it("submits a draft", async () => {
    const fetchMock = mockFetch(
      routes(
        view({ status: "draft", classification: null }, { isMine: true }),
        {
          "/api/dfi/requests/jdg-1/submit": view({}, { isMine: true }),
        },
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.getByText("提出すると分類されます。")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "提出する" }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) => String(url).endsWith("/submit")),
      ).toBe(true),
    );
  });

  it("cannot review their own request, and sees the Decision Brief", async () => {
    mockFetch(routes(view({}, { isMine: true })));
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.queryByRole("button", { name: "合意を記録する" })).toBeNull();
    expect(screen.getByText(/L3 リードの判断/)).toBeInTheDocument();
    expect(screen.getByText("利用条件を確認すること")).toBeInTheDocument();
    expect(
      screen.getByText(/あなたが読める資料だけを表示します/),
    ).toBeInTheDocument();
  });

  it("can ask the next owner only after the deadline has passed", async () => {
    mockFetch(routes(view({}, { isMine: true, overdue: false })));
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(
      screen.getByRole("button", { name: /次の担当に依頼する/ }),
    ).toBeDisabled();
    expect(
      screen.getByText(/待つだけでは合意にはなりません/),
    ).toBeInTheDocument();
    cleanup();

    const fetchMock = mockFetch(
      routes(view({}, { isMine: true, overdue: true }), {
        "/api/dfi/requests/jdg-1/escalate": view(
          { status: "escalation_requested" },
          { isMine: true },
        ),
      }),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(
      screen.getAllByText("期限超過", { exact: false }).length,
    ).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: /次の担当に依頼する/ }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/escalate"),
      );
      expect(JSON.parse(String(post![1]!.body))).toEqual({
        reason: "due_date_passed",
      });
    });
  });

  it("reads the reviewer's note and answers with a new revision", async () => {
    const fetchMock = mockFetch(
      routes(
        view(
          {
            status: "needs_information",
            reviewNote: "利用条件を教えてください",
          },
          { isMine: true },
        ),
        {
          "/api/dfi/requests/jdg-1/resubmit": view(
            { revision: 2 },
            { isMine: true },
          ),
        },
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.getByText("利用条件を教えてください")).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "情報を足して再提出する" }),
    );
    fireEvent.change(
      screen.getByLabelText("判断してほしいこと", {
        selector: "#dfi-answer-question",
      }),
      {
        target: { value: "A 案件のみ追加するか" },
      },
    );
    fireEvent.click(screen.getByRole("button", { name: "修正して再提出する" }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/resubmit"),
      );
      const body = JSON.parse(String(post![1]!.body));
      expect(body.question).toBe("A 案件のみ追加するか");
      expect(body.decisionType).toBe("verification_scope_change");
      expect(body.dueAt).toMatch(/Z$/);
    });
  });

  it("is told why a formal-route or unregistered request cannot be reviewed here", async () => {
    mockFetch(
      routes(
        view(
          { classification: { ...L3, proposedLevel: "l4", ownerRole: null } },
          { isMine: true },
        ),
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.getByText(/正式な承認の導線に回す種類/)).toBeInTheDocument();
    cleanup();

    mockFetch(
      routes(
        view(
          {
            classification: {
              ...L3,
              proposedLevel: null,
              ownerRole: null,
              state: "needs_policy_review",
              reasonCodes: ["policy_undefined"],
            },
          },
          { isMine: true },
        ),
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    expect(screen.getByText(/ポリシーの確認が必要です/)).toBeInTheDocument();
    expect(screen.getByText("該当するポリシーが無い")).toBeInTheDocument();
  });
});

describe("an administrator", () => {
  it("sees the access record and no requests or form", async () => {
    setIdentity("admin", "a-admin");
    mockFetch({
      "/api/dfi/features": { dfi: true },
      "/api/dfi/audit": {
        events: [
          {
            action: "view_request",
            actorId: "demo-member",
            actorRole: "member",
            eventId: "e1",
            occurredAt: "2026-11-17T09:00:00Z",
            outcome: "denied",
            targetId: "jdg-1",
            detail: "not_visible",
          },
        ],
      },
      "/api/people/me": new Response("{}", { status: 404 }),
    });
    renderWithClient(<DfiWorkspace />);
    expect(await screen.findByText("依頼の閲覧")).toBeInTheDocument();
    expect(screen.getByText("✕ 拒否")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "下書きとして作る" }),
    ).toBeNull();
    expect(screen.queryByText("依頼の一覧")).toBeNull();
  });
});
