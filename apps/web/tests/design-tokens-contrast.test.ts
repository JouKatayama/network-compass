// @vitest-environment node
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

// There is no accessibility checker among the dependencies, so the one rule that can be checked
// without a browser is checked here: the text colors of the base theme keep a contrast ratio of at
// least 4.5:1 on every surface they are put on.

const CSS = readFileSync(resolve(__dirname, "../app/globals.css"), "utf8");
const ROOT = /^:root\s*\{([^}]*)\}/m.exec(CSS)?.[1] ?? "";

function token(name: string): string {
  const match = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})\\s*;`).exec(ROOT);
  if (!match?.[1]) throw new Error(`--${name} is not a #rrggbb color in :root`);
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

const SURFACES = ["surface", "canvas", "surface-raised", "surface-soft"];
const TEXTS = [
  "text",
  "text-soft",
  "muted",
  "accent",
  "accent-bright",
  "danger",
  "mint-text",
];

describe("text colors on the base theme", () => {
  for (const text of TEXTS) {
    for (const surface of SURFACES) {
      it(`--${text} on --${surface} is at least 4.5:1`, () => {
        const ratio = contrast(token(text), token(surface));
        expect(
          ratio,
          `${token(text)} on ${token(surface)} = ${ratio.toFixed(2)}`,
        ).toBeGreaterThanOrEqual(4.5);
      });
    }
  }

  it("the strip on every screen is white on a dark purple", () => {
    const banner =
      /\.synthetic-banner\s*\{[^}]*background:\s*(#[0-9a-fA-F]{6})/.exec(
        readFileSync(resolve(__dirname, "../app/shell.css"), "utf8"),
      )?.[1];
    expect(banner).toBeDefined();
    expect(contrast("#ffffff", banner as string)).toBeGreaterThanOrEqual(7);
  });

  it("--mint (the fill color) is never used as a text color: text uses --mint-text", () => {
    expect(CSS).not.toMatch(/(^|[;{\s])color:\s*var\(--mint\)/m);
  });

  it("the dark areas (graph, drawer) keep a light text green on their own dark surfaces", () => {
    const dark = /\.graph-panel,[^{]*\{([^}]*)\}/.exec(CSS)?.[1] ?? "";
    const pick = (name: string) =>
      new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(dark)?.[1] as string;
    for (const surface of [
      "surface",
      "canvas",
      "surface-raised",
      "surface-soft",
    ]) {
      expect(
        contrast(pick("mint-text"), pick(surface)),
        `--mint-text on dark --${surface}`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });
});
