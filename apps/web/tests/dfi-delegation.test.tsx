import { cleanup, fireEvent, screen } from "@testing-library/react";

import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import type { JudgmentRequest, RequestView } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

function view(
  rest: Partial<Omit<RequestView, "request">> = {},
  request: Partial<JudgmentRequest> = {},
): RequestView {
  return {
    canReview: true,
    disclaimer:
      "合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。",
    isMine: false,
    overdue: false,
    sources: [],
    viaDelegation: null,
    request: {
      classification: {
        escalationOwnerRole: null,
        ownerRole: "pl",
        policyRuleId: "synthetic-policy-l3-02",
        policyVersion: "dfi-policy-v1",
        proposedLevel: "l3",
        reasonCodes: [],
        reviewRequired: true,
        state: "classified",
        unresolvedConditions: [],
      },
      dataClass: "synthetic",
      decisionType: "priority_change",
      dueAt: "2026-11-20T09:00:00Z",
      mode: "shadow",
      options: [],
      projectRef: "project-demo-a",
      question: "優先順位を入れ替えるか",
      requestId: "jdg-1",
      requesterRef: "demo-member",
      reviewNote: null,
      revision: 1,
      riskFlags: [],
      sourceRefs: [],
      status: "pending_review",
      taskRef: null,
      ...request,
    },
    ...rest,
  };
}

function routes(current: RequestView, events: unknown[] = []) {
  return {
    "/api/dfi/features": { dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/requests/jdg-1/history": { events },
    "/api/dfi/requests/jdg-1": current,
    "/api/dfi/requests": { requests: [current] },
    "/api/people/me": new Response("{}", { status: 404 }),
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

async function openDetail() {
  fireEvent.click(
    await screen.findByRole("button", { name: /優先順位を入れ替えるか/ }),
  );
  return screen.findByRole("region", { name: "依頼の詳細" });
}

describe("delegation", () => {
  it("tells a delegate they are reviewing as a delegate, within limits", async () => {
    window.sessionStorage.setItem("dfi-role", "peer_reviewer");
    mockFetch(routes(view({ viaDelegation: "del-demo-1" })));
    renderWithClient(<DfiWorkspace />);
    const detail = await openDetail();
    expect(detail).toHaveTextContent("del-demo-1");
    expect(detail).toHaveTextContent("代理としての審査");
    expect(detail).toHaveTextContent("案件・レベル・期間で限られ");
    expect(
      screen.getByRole("button", { name: "合意を記録する" }),
    ).toBeEnabled();
  });

  it("shows no delegation notice to the owner who reviews in their own right", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    mockFetch(routes(view()));
    renderWithClient(<DfiWorkspace />);
    const detail = await openDetail();
    expect(detail).not.toHaveTextContent("代理としての審査");
  });

  it("marks a delegated step in the history and not the others", async () => {
    mockFetch(
      routes(
        view(
          { isMine: true, canReview: false },
          { status: "agreed_on_record" },
        ),
        [
          {
            actorRef: "demo-member",
            delegationId: null,
            eventType: "submit",
            newStatus: "pending_review",
            oldStatus: "draft",
            occurredAt: "2026-11-18T09:00:00Z",
            policyVersion: "dfi-policy-v1",
            reasonCode: null,
            revision: 1,
          },
          {
            actorRef: "demo-peer-reviewer",
            delegationId: "del-demo-1",
            eventType: "record_agreement",
            newStatus: "agreed_on_record",
            oldStatus: "pending_review",
            occurredAt: "2026-11-18T10:00:00Z",
            policyVersion: "dfi-policy-v1",
            reasonCode: null,
            revision: 1,
          },
        ],
      ),
    );
    renderWithClient(<DfiWorkspace />);
    await openDetail();
    const table = await screen.findByRole("table", {
      name: "状態の履歴（古い順）",
    });
    const rows = screen.getAllByRole("row").filter((r) => table.contains(r));
    const row = (who: string) =>
      rows.find((r) => r.textContent?.includes(who))!;
    expect(row("demo-peer-reviewer")).toHaveTextContent(
      "代理（委任 del-demo-1）",
    );
    expect(row("demo-member")).not.toHaveTextContent("代理");
  });
});
