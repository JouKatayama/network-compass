import { act, render, screen } from "@testing-library/react";

import { LocaleProvider, useLocale } from "../lib/i18n/locale-context";
import { useProjectSkillNames } from "../lib/browser-storage";

function Probe() {
  const { locale, toggle } = useLocale();
  return (
    <button onClick={toggle} type="button">
      locale:{locale}
    </button>
  );
}

function renderProbe() {
  return render(
    <LocaleProvider>
      <Probe />
    </LocaleProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
});

describe("LocaleProvider", () => {
  it("is Japanese when nothing is saved", () => {
    renderProbe();
    expect(screen.getByRole("button")).toHaveTextContent("locale:ja");
  });

  it("applies a saved English choice", () => {
    localStorage.setItem("nc-locale", "en");
    renderProbe();
    expect(screen.getByRole("button")).toHaveTextContent("locale:en");
  });

  it("switches and remembers the choice", () => {
    renderProbe();
    act(() => screen.getByRole("button").click());
    expect(screen.getByRole("button")).toHaveTextContent("locale:en");
    expect(localStorage.getItem("nc-locale")).toBe("en");
    act(() => screen.getByRole("button").click());
    expect(screen.getByRole("button")).toHaveTextContent("locale:ja");
    expect(localStorage.getItem("nc-locale")).toBe("ja");
  });

  it("still switches for this visit when storage is blocked", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    renderProbe();
    expect(screen.getByRole("button")).toHaveTextContent("locale:ja");
    act(() => screen.getByRole("button").click());
    expect(screen.getByRole("button")).toHaveTextContent("locale:en");
  });
});

function Skills() {
  return <p>skills:{JSON.stringify(useProjectSkillNames())}</p>;
}

describe("useProjectSkillNames", () => {
  it("is empty when nothing, or something unusable, is stored", () => {
    const { unmount } = render(<Skills />);
    expect(screen.getByText("skills:[]")).toBeInTheDocument();
    unmount();

    sessionStorage.setItem("nc_project_skill_names", "not json");
    const second = render(<Skills />);
    expect(screen.getByText("skills:[]")).toBeInTheDocument();
    second.unmount();

    sessionStorage.setItem("nc_project_skill_names", '{"a":1}');
    render(<Skills />);
    expect(screen.getByText("skills:[]")).toBeInTheDocument();
  });

  it("returns the stored skill names", () => {
    sessionStorage.setItem(
      "nc_project_skill_names",
      JSON.stringify(["Python", "SQL"]),
    );
    render(<Skills />);
    expect(screen.getByText('skills:["Python","SQL"]')).toBeInTheDocument();
  });
});
