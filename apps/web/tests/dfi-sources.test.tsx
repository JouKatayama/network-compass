import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import type { JudgmentRequest, RequestView } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const PROCEDURE = {
  sourceId: "src-demo-procedure",
  title: "検証手順書（合成）",
};
const RISK = {
  sourceId: "src-demo-risk-memo",
  title: "リスク整理メモ（合成）",
};

function view(
  request: Partial<JudgmentRequest> = {},
  rest: Partial<Omit<RequestView, "request">> = {},
): RequestView {
  return {
    canReview: false,
    disclaimer:
      "合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。",
    isMine: true,
    overdue: false,
    sources: [],
    viaDelegation: null,
    request: {
      classification: null,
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
      status: "draft",
      taskRef: null,
      ...request,
    },
    ...rest,
  };
}

function routes(current: RequestView, extra: Record<string, unknown> = {}) {
  return {
    "/api/dfi/features": { dfi: true },
    "/api/dfi/sources": { sources: [PROCEDURE] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/requests/jdg-1/history": { events: [] },
    "/api/dfi/requests/jdg-1": current,
    "/api/dfi/requests": { requests: [current] },
    "/api/people/me": new Response("{}", { status: 404 }),
    ...extra,
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

async function openDetail() {
  fireEvent.click(
    await screen.findByRole("button", { name: /検証対象にデータセットB/ }),
  );
  return screen.findByRole("region", { name: "依頼の詳細" });
}

describe("options and sources in the form", () => {
  it("offers only the sources the caller may read and sends the choices", async () => {
    const fetchMock = mockFetch(
      routes(view(), {
        "/api/dfi/requests": (init?: RequestInit) =>
          init?.method === "POST" ? view() : { requests: [] },
      }),
    );
    renderWithClient(<DfiWorkspace />);
    fireEvent.click(await screen.findByLabelText(PROCEDURE.title));
    expect(screen.queryByLabelText(RISK.title)).toBeNull();
    fireEvent.change(screen.getByLabelText("判断してほしいこと"), {
      target: { value: "追加するか" },
    });
    fireEvent.change(screen.getByLabelText("選択肢"), {
      target: { value: "案A: 追加する\n\n  案B: 見送る  \n" },
    });
    fireEvent.click(screen.getByRole("button", { name: "下書きとして作る" }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([, init]) => init?.method === "POST",
      );
      const body = JSON.parse(String(post![1]!.body));
      expect(body.options).toEqual(["案A: 追加する", "案B: 見送る"]);
      expect(body.sourceRefs).toEqual([PROCEDURE.sourceId]);
    });
  });

  it("refuses more than five, or repeated, options before anything is sent", async () => {
    mockFetch(routes(view(), { "/api/dfi/requests": { requests: [] } }));
    renderWithClient(<DfiWorkspace />);
    const create = await screen.findByRole("button", {
      name: "下書きとして作る",
    });
    fireEvent.change(screen.getByLabelText("判断してほしいこと"), {
      target: { value: "追加するか" },
    });
    expect(create).toBeEnabled();
    fireEvent.change(screen.getByLabelText("選択肢"), {
      target: { value: "1\n2\n3\n4\n5\n6" },
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("5 つまで");
    expect(create).toBeDisabled();
    fireEvent.change(screen.getByLabelText("選択肢"), {
      target: { value: "案A\n案A" },
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("重複");
    expect(create).toBeDisabled();
    fireEvent.change(screen.getByLabelText("選択肢"), {
      target: { value: "案A\n案B" },
    });
    expect(create).toBeEnabled();
  });

  it("says a source is unusable without saying whether it exists", async () => {
    mockFetch(
      routes(view(), {
        "/api/dfi/requests": (init?: RequestInit) =>
          init?.method === "POST"
            ? new Response(
                JSON.stringify({ error: { code: "DFI_SOURCE_NOT_AVAILABLE" } }),
                { status: 422 },
              )
            : { requests: [] },
      }),
    );
    renderWithClient(<DfiWorkspace />);
    fireEvent.change(await screen.findByLabelText("判断してほしいこと"), {
      target: { value: "追加するか" },
    });
    fireEvent.click(screen.getByRole("button", { name: "下書きとして作る" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("選んだ出典は使えません");
    expect(alert.textContent).not.toMatch(/存在|権限がありません/);
  });
});

describe("options and sources in the Decision Brief", () => {
  it("lists the options and only the sources the viewer may read", async () => {
    mockFetch(
      routes(
        view(
          {
            options: ["案A: 追加する", "案B: 見送る"],
            sourceRefs: [PROCEDURE.sourceId],
          },
          { sources: [PROCEDURE] },
        ),
      ),
    );
    renderWithClient(<DfiWorkspace />);
    const detail = await openDetail();
    expect(detail).toHaveTextContent("案A: 追加する");
    expect(detail).toHaveTextContent("案B: 見送る");
    expect(detail).toHaveTextContent(PROCEDURE.title);
    expect(detail).not.toHaveTextContent(RISK.title);
  });

  it("looks the same whether nothing was attached or everything attached is unreadable", async () => {
    mockFetch(routes(view()));
    renderWithClient(<DfiWorkspace />);
    const detail = await openDetail();
    expect(detail).toHaveTextContent("添付なし");
    expect(detail).toHaveTextContent("登録なし");
    expect(detail).not.toHaveTextContent(/\d+\s*件/);
  });

  it("carries the options and sources into the answer to a request for information", async () => {
    const fetchMock = mockFetch(
      routes(
        view(
          {
            options: ["案A: 追加する"],
            sourceRefs: [PROCEDURE.sourceId],
            status: "needs_information",
            reviewNote: "根拠を足してください",
          },
          { sources: [PROCEDURE] },
        ),
        { "/api/dfi/requests/jdg-1/resubmit": view({ revision: 2 }) },
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    fireEvent.click(
      screen.getByRole("button", { name: "情報を足して再提出する" }),
    );
    expect(
      (document.querySelector("#dfi-answer-options") as HTMLTextAreaElement)
        .value,
    ).toBe("案A: 追加する");
    fireEvent.change(document.querySelector("#dfi-answer-options")!, {
      target: { value: "案A: 追加する\n案B: 見送る" },
    });
    fireEvent.click(screen.getByRole("button", { name: "修正して再提出する" }));
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/resubmit"),
      );
      const body = JSON.parse(String(post![1]!.body));
      expect(body.options).toEqual(["案A: 追加する", "案B: 見送る"]);
      expect(body.sourceRefs).toEqual([PROCEDURE.sourceId]);
    });
  });
});
