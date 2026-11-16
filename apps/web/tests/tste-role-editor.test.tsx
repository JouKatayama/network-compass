import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ProjectStudio } from "../features/tste/project-studio";
import type { ProjectOverview } from "../lib/api/tste";
import {
  OVERVIEW,
  cloneRun,
  mockFetch,
  renderWithClient,
  setRole,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/projects",
  useSearchParams: () => new URLSearchParams(),
}));

const URL_SUFFIX = "/datasets/demo-five/roles/role-ai-design";

function edited(title: string): ProjectOverview {
  const copy = structuredClone(OVERVIEW);
  const role = copy.roles.find((r) => r.roleId === "role-ai-design");
  if (role) role.title = title;
  return copy;
}

async function open(extra: Record<string, unknown> = {}) {
  const fetchMock = mockFetch({ ...studioRoutes(cloneRun()), ...extra });
  renderWithClient(<ProjectStudio />);
  await screen.findByRole("table", { name: /Role 条件/ });
  return fetchMock;
}

async function startEditing() {
  fireEvent.click(screen.getByRole("button", { name: "AI設計 を編集" }));
  return screen.findByRole("form", { name: "AI設計 の編集" });
}

function putBody(fetchMock: ReturnType<typeof mockFetch>) {
  const call = fetchMock.mock.calls.find(
    ([url, init]) => String(url).endsWith(URL_SUFFIX) && init?.method === "PUT",
  );
  return call ? JSON.parse(String(call[1]?.body)) : undefined;
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("ProjectStudio — who can edit", () => {
  it.each(["pl", "staffing"])("offers editing to %s", async (role) => {
    setRole(role);
    await open();
    expect(screen.getAllByRole("button", { name: /を編集$/ })).toHaveLength(
      OVERVIEW.roles.length,
    );
  });

  it("lets tno_hr see the cards but not edit them", async () => {
    setRole("tno_hr");
    await open();
    expect(screen.queryByRole("button", { name: /を編集$/ })).toBeNull();
  });

  it.each(["admin", "member"])(
    "does not load the cards for %s at all, and says why",
    async (role) => {
      setRole(role, role === "member" ? "p-a" : "");
      const fetchMock = mockFetch(studioRoutes(cloneRun()));
      renderWithClient(<ProjectStudio />);
      expect(await screen.findByRole("note")).toHaveTextContent(
        "は、いまのロール",
      );
      expect(screen.queryByRole("button", { name: /を編集$/ })).toBeNull();
      expect(screen.queryByRole("table")).toBeNull();
      expect(
        fetchMock.mock.calls.some(([url]) => /\/overview/.test(String(url))),
      ).toBe(false);
    },
  );

  it("says what can and cannot be edited", async () => {
    await open();
    expect(
      screen.getByText(/Role 条件は、PL \/ Staffing が編集できます/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/新しい Role の追加と取り込みは未対応/),
    ).toBeInTheDocument();
  });
});

describe("RoleEditor", () => {
  it("opens with the role's current values and explains what stays fixed", async () => {
    await open();
    const form = await startEditing();
    expect(within(form).getByLabelText("Role 名")).toHaveValue("AI設計");
    expect(within(form).getByLabelText("稼働")).toHaveValue("16");
    expect(within(form).getByLabelText("スキル 1")).toHaveValue("TEC-AIDESIGN");
    expect(within(form).getByLabelText("確認水準 1")).toHaveValue("L3");
    expect(form).toHaveTextContent(
      "期間と絶対条件（承認・契約など）はここでは変更しません",
    );
    expect(form).toHaveTextContent(
      "これまでの実行結果は保存時の条件のまま残ります",
    );
  });

  it("saves exactly what was entered and shows the new card", async () => {
    const fetchMock = await open({
      [`*${URL_SUFFIX}`]: edited("AI設計（改）"),
    });
    const form = await startEditing();
    fireEvent.change(within(form).getByLabelText("Role 名"), {
      target: { value: "  AI設計（改） " },
    });
    fireEvent.change(within(form).getByLabelText("稼働"), {
      target: { value: "12" },
    });
    fireEvent.change(within(form).getByLabelText("レビュー接点"), {
      target: { value: "3" },
    });
    fireEvent.change(within(form).getByLabelText("確認水準 1"), {
      target: { value: "L4" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));

    await waitFor(() => expect(putBody(fetchMock)).toBeDefined());
    const body = putBody(fetchMock);
    expect(body).toMatchObject({
      allowsStretch: true,
      capacityHoursPerWeek: 12,
      isCritical: true,
      requiredReviewTouchpointsPerWeek: 3,
      title: "AI設計（改）",
    });
    expect(body.requiredSkills[0]).toEqual({
      minEvidenceLevel: "L4",
      mustVerify: true,
      severity: "hard",
      skillId: "TEC-AIDESIGN",
    });
    expect(Object.keys(body).sort()).toEqual(
      [
        "allowsStretch",
        "capacityHoursPerWeek",
        "isCritical",
        "objective",
        "requiredReviewTouchpointsPerWeek",
        "requiredSkills",
        "title",
      ].sort(),
    );
    await waitFor(() => expect(screen.queryByRole("form")).toBeNull());
    expect(screen.getByText("AI設計（改）")).toBeInTheDocument();
  });

  it("never sends the role's id, period or hard rules", async () => {
    const fetchMock = await open({ [`*${URL_SUFFIX}`]: edited("x") });
    const form = await startEditing();
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() => expect(putBody(fetchMock)).toBeDefined());
    const keys = Object.keys(putBody(fetchMock));
    for (const forbidden of ["roleId", "projectId", "period", "hardRules"]) {
      expect(keys).not.toContain(forbidden);
    }
  });

  it("cancels without sending anything", async () => {
    const fetchMock = await open();
    const form = await startEditing();
    fireEvent.change(within(form).getByLabelText("Role 名"), {
      target: { value: "変えた" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "キャンセル" }));
    expect(screen.queryByRole("form")).toBeNull();
    expect(putBody(fetchMock)).toBeUndefined();
    expect(screen.queryByText("変えた")).toBeNull();
  });

  it.each([
    ["Role 名", "", "Role 名を入力してください"],
    ["目的", "  ", "目的を入力してください"],
    ["稼働", "0", "稼働は 0 より大きく 60 時間以下"],
    ["稼働", "61", "稼働は 0 より大きく 60 時間以下"],
    ["稼働", "", "稼働は 0 より大きく 60 時間以下"],
    ["稼働", "abc", "稼働は 0 より大きく 60 時間以下"],
    ["レビュー接点", "21", "レビュー接点は 0〜20 の整数"],
    ["レビュー接点", "1.5", "レビュー接点は 0〜20 の整数"],
    ["レビュー接点", "", "レビュー接点は 0〜20 の整数"],
  ])("blocks saving when %s is %j", async (label, value, message) => {
    const fetchMock = await open();
    const form = await startEditing();
    fireEvent.change(within(form).getByLabelText(label), { target: { value } });
    expect(within(form).getByRole("alert")).toHaveTextContent(message);
    const save = within(form).getByRole("button", { name: "保存する" });
    expect(save).toBeDisabled();
    fireEvent.submit(form);
    expect(putBody(fetchMock)).toBeUndefined();
  });

  it("does not allow a role with no required skill", async () => {
    await open();
    const form = await startEditing();
    fireEvent.click(
      within(form).getByRole("button", { name: "スキル 1 を外す" }),
    );
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "必要スキルを 1 つ以上設定してください",
    );
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeDisabled();
  });

  it("adds a skill that is not used yet, and never the same one twice", async () => {
    await open();
    const form = await startEditing();
    const before = within(form).getAllByLabelText(/^スキル \d+$/).length;
    fireEvent.click(within(form).getByRole("button", { name: "スキルを追加" }));
    const selects = within(form).getAllByLabelText(
      /^スキル \d+$/,
    ) as HTMLSelectElement[];
    expect(selects).toHaveLength(before + 1);
    const chosen = selects.map((s) => s.value);
    expect(new Set(chosen).size).toBe(chosen.length);
    for (const select of selects) {
      const others = chosen.filter((v) => v !== select.value);
      const options = within(select)
        .getAllByRole("option")
        .map((o) => (o as HTMLOptionElement).value);
      expect(options.filter((o) => others.includes(o))).toEqual([]);
    }
  });

  it("changes how a skill counts: required or reference only", async () => {
    const fetchMock = await open({ [`*${URL_SUFFIX}`]: edited("x") });
    const form = await startEditing();
    fireEvent.change(within(form).getByLabelText("扱い 1"), {
      target: { value: "soft" },
    });
    fireEvent.click(within(form).getByLabelText("検証必須"));
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() => expect(putBody(fetchMock)).toBeDefined());
    expect(putBody(fetchMock).requiredSkills[0]).toMatchObject({
      mustVerify: false,
      severity: "soft",
    });
  });

  it("shows a safe message when the server refuses, and keeps the form open", async () => {
    await open({
      [`*${URL_SUFFIX}`]: new Response(
        JSON.stringify({
          error: { code: "TSTE_INVALID_REQUEST", message: "internal detail" },
        }),
        { status: 422 },
      ),
    });
    const form = await startEditing();
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    const alert = await within(form).findByText("入力内容を確認してください。");
    expect(alert).not.toHaveTextContent("internal detail");
    expect(
      screen.getByRole("form", { name: "AI設計 の編集" }),
    ).toBeInTheDocument();
  });

  it("opens one editor at a time", async () => {
    await open();
    await startEditing();
    fireEvent.click(screen.getByRole("button", { name: "QA を編集" }));
    expect(
      await screen.findByRole("form", { name: "QA の編集" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "AI設計 の編集" })).toBeNull();
  });
});
