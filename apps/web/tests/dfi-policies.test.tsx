import { cleanup, screen, waitFor, within } from "@testing-library/react";

import { PoliciesView } from "../features/dfi/policies-view";
import type { CopySource, DelegationList, PolicyView } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi/policies",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

const SOURCE: CopySource = {
  copiedOn: "2026-12-05",
  dataClass: "synthetic",
  sourceLabel: "合成の権限表（試験用）",
  sourceUpdatedOn: "2026-12-01",
  sourceVersion: "copy-2",
};

const POLICY: PolicyView = {
  asOf: "2026-12-11",
  dataClass: "synthetic",
  disclaimer: "合成データ・Shadow Mode。",
  formalRoute: {
    delegable: false,
    level: "l4",
    ruleId: "synthetic-gate-l4",
    triggers: ["contract", "budget", "personnel", "personal_data", "security"],
  },
  mode: "shadow",
  needsReview: [],
  source: SOURCE,
  note: "ここに無い判断の種類は「要確認」になり、いちばん低い段階とは読みません。",
  policyVersion: "dfi-policy-v1",
  rules: [
    {
      confirmConditions: [],
      decisionType: "internal_doc_structure",
      delegable: true,
      escalationOwnerRole: null,
      level: "l1",
      ownerRole: "requester",
      ruleId: "synthetic-policy-l1-01",
      standing: "in_force",
      validFrom: "2026-01-01",
      validUntil: null,
    },
    {
      confirmConditions: ["利用条件を確認すること"],
      decisionType: "verification_scope_change",
      delegable: true,
      escalationOwnerRole: "sponsor",
      level: "l3",
      ownerRole: "pl",
      ruleId: "synthetic-policy-l3-01",
      standing: "in_force",
      validFrom: "2026-01-01",
      validUntil: null,
    },
    {
      confirmConditions: [],
      decisionType: "contract_terms",
      delegable: false,
      escalationOwnerRole: null,
      level: "l4",
      ownerRole: null,
      ruleId: "synthetic-policy-l4-01",
      standing: "in_force",
      validFrom: "2026-01-01",
      validUntil: null,
    },
  ],
};

const DELEGATIONS: DelegationList = {
  asOf: "2026-12-11T09:00:00Z",
  dataClass: "synthetic",
  delegations: [
    {
      basis: "PL 不在期間の代理（合成）",
      delegateRef: "demo-peer-reviewer",
      delegationId: "del-demo-1",
      delegatorRole: "pl",
      maxLevel: "l3",
      projectRef: "project-demo-a",
      standing: "active",
      validFrom: "2026-11-01T00:00:00Z",
      validUntil: "2030-12-31T00:00:00Z",
    },
  ],
  disclaimer: "合成データ・Shadow Mode。",
  mode: "shadow",
  source: SOURCE,
  note: "委任は、台帳に記録があるときだけ成り立ちます。",
};

function world(extra: Record<string, unknown> = {}, dfi = true) {
  return mockFetch({
    "/api/dfi/delegations": DELEGATIONS,
    "/api/dfi/features": { analytics: false, dfi },
    "/api/dfi/policies": POLICY,
    "/api/people/me": { displayName: "T", personId: "x" },
    ...extra,
  });
}

describe("Rules and delegation (UI-21)", () => {
  it("shows each rule with its level, owner, escalation, conditions, period and whether it can be delegated", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    world();
    renderWithClient(<PoliciesView />);
    const rows = await screen.findAllByTestId("dfi-rule");
    expect(rows).toHaveLength(3);
    expect(rows[2]).toHaveTextContent("できない");
    expect(rows[0]).toHaveTextContent("できる（L3 まで）");
    expect(rows[1]).toHaveTextContent("検証対象の範囲の変更");
    expect(rows[1]).toHaveTextContent("L3 リードの判断");
    expect(rows[1]).toHaveTextContent("PL");
    expect(rows[1]).toHaveTextContent("スポンサー");
    expect(rows[1]).toHaveTextContent("利用条件を確認すること");
    expect(rows[1]).toHaveTextContent("2026-01-01 から 期限なし");
    expect(rows[1]).toHaveTextContent("有効");
    expect(rows[1]).toHaveTextContent("できる（L3 まで）");
    expect(screen.getByTestId("dfi-policy-version")).toHaveTextContent(
      "dfi-policy-v1",
    );
  });

  it("writes 情報未確認 where a rule has no escalation owner, never a guess", async () => {
    world();
    renderWithClient(<PoliciesView />);
    const rows = await screen.findAllByTestId("dfi-rule");
    expect(rows[0]).toHaveTextContent("情報未確認");
  });

  it("says L4 cannot be delegated, lists what leads to it, and records no approval", async () => {
    world();
    renderWithClient(<PoliciesView />);
    const formal = await screen.findByTestId("dfi-formal-route");
    expect(formal).toHaveTextContent("委任できません");
    expect(formal).toHaveTextContent("承認の記録をしません");
    const triggers = screen.getByRole("list", { name: "L4 になる印" });
    expect(within(triggers).getAllByRole("listitem")).toHaveLength(5);
  });

  it("shows a conflict as needing review, and says nothing is wrong when there is none", async () => {
    world();
    const { unmount } = renderWithClient(<PoliciesView />);
    expect(await screen.findByTestId("dfi-needs-review")).toHaveTextContent(
      "食い違いは、見つかっていません",
    );
    unmount();
    world({
      "/api/dfi/policies": { ...POLICY, needsReview: ["priority_change"] },
    });
    renderWithClient(<PoliciesView />);
    await waitFor(() =>
      expect(screen.getByTestId("dfi-needs-review")).toHaveTextContent(
        "要確認",
      ),
    );
    expect(screen.getByTestId("dfi-needs-review")).toHaveTextContent(
      "優先順位の変更",
    );
  });

  it("offers no way to change a rule: the only control is disabled and says why", async () => {
    world();
    renderWithClient(<PoliciesView />);
    await screen.findAllByTestId("dfi-rule");
    const button = screen.getByRole("button", { name: "規則の変更を提案する" });
    expect(button).toBeDisabled();
    expect(screen.getByText(/この画面からは、できません/)).toBeVisible();
    // Nothing in the rules or the ledger can be edited (the identity switch is not part of them).
    const sections = [
      "判断の規則",
      "L4 正式な承認の導線",
      "規則の変更",
      "委任の台帳",
    ];
    for (const name of sections) {
      const region = screen.getByRole("region", { name: new RegExp(name) });
      expect(within(region).queryByRole("textbox")).toBeNull();
      expect(within(region).queryByRole("checkbox")).toBeNull();
      expect(within(region).queryByRole("combobox")).toBeNull();
    }
  });

  it("shows the delegation ledger to a reviewer, with its basis and whether it is in effect now", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    world();
    renderWithClient(<PoliciesView />);
    const row = await screen.findByTestId("dfi-delegation");
    expect(row).toHaveTextContent("demo-peer-reviewer");
    expect(row).toHaveTextContent("PL 不在期間の代理（合成）");
    expect(row).toHaveTextContent("いま有効");
    expect(row).toHaveTextContent("L3 リードの判断");
  });

  it("tells a member the ledger is not theirs to see, without an error and without the rules breaking", async () => {
    window.sessionStorage.setItem("dfi-role", "member");
    world({
      "/api/dfi/delegations": new Response(
        JSON.stringify({ error: { code: "DFI_FORBIDDEN" } }),
        { headers: { "content-type": "application/json" }, status: 403 },
      ),
    });
    renderWithClient(<PoliciesView />);
    expect(
      await screen.findByTestId("dfi-delegations-closed"),
    ).toHaveTextContent("この立場では、委任の台帳は見られません");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(await screen.findAllByTestId("dfi-rule")).toHaveLength(3);
    // the rules still say where they came from; the closed ledger shows no source line
    expect(screen.getByTestId("dfi-policy-source")).toHaveTextContent(
      "正本の版 copy-2",
    );
    expect(screen.queryByTestId("dfi-delegation-source")).toBeNull();
  });

  it("fails the rules section with a retry and leaves the ledger alone", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    world({ "/api/dfi/policies": new Response("{}", { status: 500 }) });
    renderWithClient(<PoliciesView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "規則を読み込めませんでした",
    );
    expect(screen.getByRole("button", { name: "再試行" })).toBeVisible();
    expect(await screen.findByTestId("dfi-delegation")).toBeVisible();
  });

  it("tells an administrator the rules are not theirs, without a retry button that could not help", async () => {
    window.sessionStorage.setItem("dfi-role", "admin");
    const refused = () =>
      new Response(JSON.stringify({ error: { code: "DFI_FORBIDDEN" } }), {
        headers: { "content-type": "application/json" },
        status: 403,
      });
    world({
      "/api/dfi/delegations": refused(),
      "/api/dfi/policies": refused(),
    });
    renderWithClient(<PoliciesView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "許可されていません",
    );
    expect(screen.queryByRole("button", { name: "再試行" })).toBeNull();
    expect(screen.queryAllByTestId("dfi-rule")).toHaveLength(0);
  });

  it("says Decision Flow is off when it is off, and asks for nothing", async () => {
    const fetchMock = world({}, false);
    renderWithClient(<PoliciesView />);
    expect(
      await screen.findByText(/判断フローはまだ有効になっていません/),
    ).toBeVisible();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/policies")),
    ).toBe(false);
  });

  it("says where the rules and the ledger came from, and that this is a read-only copy", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    world();
    renderWithClient(<PoliciesView />);
    await screen.findAllByTestId("dfi-rule");
    for (const id of ["dfi-policy-source", "dfi-delegation-source"]) {
      const line = await screen.findByTestId(id);
      expect(line).toHaveTextContent("合成の権限表（試験用）");
      expect(line).toHaveTextContent("正本の版 copy-2");
      expect(line).toHaveTextContent("正本の更新 2026-12-01");
      expect(line).toHaveTextContent("写した日 2026-12-05");
      expect(line).toHaveTextContent("読み取り専用の写し");
    }
  });

  it("uses no score, rank, percentage or the word approved", async () => {
    world();
    renderWithClient(<PoliciesView />);
    await screen.findAllByTestId("dfi-rule");
    const text = document.querySelector("main")?.textContent ?? "";
    expect(text).not.toMatch(/%|％|スコア|順位|推奨|承認済/);
  });
});
