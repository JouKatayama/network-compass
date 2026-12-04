// @vitest-environment node
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

// The graph, the context column and the person drawer keep a dark theme. Three things went wrong
// there without any test noticing, and each is checked here against the style sheet:
//  1. the dark scope changed the color variables but not `color`, so text with no color of its own
//     kept the light theme's dark ink on a dark panel (the legend labels were 1.3:1);
//  2. a later `background:` shorthand on the graph panel wiped its dark background color;
//  3. the drawer was placed from the top of the window, under the strip and the phone's top bar.

const CSS = readFileSync(resolve(__dirname, "../app/globals.css"), "utf8");

function block(selector: string, from = 0): string {
  const start = CSS.indexOf(selector, from);
  if (start < 0) throw new Error(`${selector} not found`);
  const open = CSS.indexOf("{", start);
  return CSS.slice(open + 1, CSS.indexOf("}", open));
}

const DARK_SCOPE = (() => {
  const at = CSS.indexOf(".graph-panel,\r\n.network-context");
  const alt = CSS.indexOf(".graph-panel,\n.network-context");
  return block(".graph-panel,", Math.max(at, alt));
})();

function darkToken(name: string): string {
  const match = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(DARK_SCOPE);
  if (!match?.[1]) throw new Error(`--${name} is not set in the dark scope`);
  return match[1];
}

function luminance(hex: string): number {
  const channel = (i: number) => {
    const v = parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(1) + 0.0722 * channel(2);
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [
    number,
    number,
  ];
  return (hi + 0.05) / (lo + 0.05);
}

describe("the dark areas of the network screen", () => {
  it("set their text color, not only the variables, so unstyled text is light on dark", () => {
    expect(DARK_SCOPE).toMatch(/(^|[;\s])color:\s*var\(--text\)\s*;/);
    expect(contrast(darkToken("text"), darkToken("surface"))).toBeGreaterThan(
      12,
    );
  });

  it("keep the muted text at 4.5:1 on every dark surface", () => {
    for (const surface of [
      "surface",
      "canvas",
      "surface-raised",
      "surface-soft",
    ]) {
      const ratio = contrast(darkToken("muted"), darkToken(surface));
      expect(
        ratio,
        `muted on ${surface} = ${ratio.toFixed(2)}`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keep the muted text at 4.5:1 on the context column, which is translucent over the light page", () => {
    const bg =
      /\.network-context\s*\{[^}]*background:\s*rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)/.exec(
        CSS,
      );
    expect(bg).not.toBeNull();
    const [r, g, bl, a] = [1, 2, 3, 4].map((i) => Number(bg?.[i]));
    const page = /:root\s*\{[^}]*--canvas:\s*(#[0-9a-fA-F]{6})/.exec(
      CSS,
    )?.[1] as string;
    const over = [0, 1, 2].map((i) => {
      const top = [r, g, bl][i] as number;
      const under = parseInt(page.slice(1 + i * 2, 3 + i * 2), 16);
      return Math.round(top * (a as number) + under * (1 - (a as number)));
    });
    const hex = `#${over.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
    for (const text of ["muted", "text-soft", "text"]) {
      const ratio = contrast(darkToken(text), hex);
      expect(
        ratio,
        `${text} on ${hex} = ${ratio.toFixed(2)}`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("give the graph panel a dark background color after its grid shorthand", () => {
    const panels = [...CSS.matchAll(/(^|\n)\.graph-panel\s*\{([^}]*)\}/g)].map(
      (m) => m[2] ?? "",
    );
    const withShorthand = panels.find((p) => /(^|[\s;])background:/.test(p));
    expect(withShorthand).toBeDefined();
    const text = withShorthand as string;
    expect(text.indexOf("background-color:")).toBeGreaterThan(
      text.indexOf("background:"),
    );
    expect(text).toMatch(/background-color:\s*#071019/);
  });

  it("show the canvas hint at 4.5:1 on the graph background", () => {
    const hint = /\.canvas-hint\s*\{([^}]*)\}/.exec(CSS)?.[1] ?? "";
    const color = /(^|[\s;])color:\s*(#[0-9a-fA-F]{6})/.exec(hint)?.[2];
    expect(
      color,
      "the hint must be a solid color, not a faded one",
    ).toBeDefined();
    expect(contrast(color as string, "#071019")).toBeGreaterThanOrEqual(4.5);
  });

  it("put the expand button's text on the lightened accent with at least 4.5:1", () => {
    const button = block(".drawer-bottom-actions .expand-connections-button {");
    expect(button).toMatch(/background:\s*var\(--accent\)/);
    expect(button).toMatch(/(^|[\s;])color:\s*var\(--canvas\)/);
    expect(
      contrast(darkToken("canvas"), darkToken("accent")),
    ).toBeGreaterThanOrEqual(4.5);
  });

  it("size the node legend like the edge legend above it", () => {
    const size = (selector: string) =>
      /font-size:\s*([\d.]+rem)/.exec(block(selector))?.[1];
    expect(size(".legend-list--nodes {")).toBeDefined();
    expect(size(".legend-list--nodes {")).toBe(size(".legend-filter-btn {"));
  });

  it("start the drawer below the strip, and below the phone's top bar on a phone", () => {
    const narrow = CSS.indexOf("@media (max-width: 980px)");
    const drawer = block(".person-drawer {", narrow);
    expect(drawer).toMatch(/top:\s*var\(--banner-h/);
    const phone = CSS.indexOf("@media (max-width: 768px)", narrow);
    expect(block(".person-drawer {", phone)).toMatch(
      /top:\s*calc\(var\(--banner-h[^)]*\)\s*\+\s*56px\)/,
    );
    const smallest = CSS.indexOf("@media (max-width: 640px)", phone);
    expect(block(".person-drawer {", smallest)).not.toMatch(/top:/);
  });
});
