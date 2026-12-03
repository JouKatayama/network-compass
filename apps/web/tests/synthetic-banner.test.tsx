import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { SyntheticModeBanner } from "../features/shared/synthetic-banner";
import { LocaleProvider } from "../lib/i18n/locale-context";

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("the strip on every screen", () => {
  it("says it is synthetic data, Shadow Mode and not connected to company systems", () => {
    render(
      <LocaleProvider>
        <SyntheticModeBanner />
      </LocaleProvider>,
    );
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("合成データ");
    expect(note).toHaveTextContent("Shadow Mode");
    expect(note).toHaveTextContent("正式な社内システム未接続");
  });
});
