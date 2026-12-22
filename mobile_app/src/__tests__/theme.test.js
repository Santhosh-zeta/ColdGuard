/**
 * Design tokens must stay readable: every text/background pair the app uses
 * has to meet WCAG 2.1 AA (4.5:1 for normal text, 3:1 for UI outlines).
 */

import { palettes, decisionColors, DECISIONS, touchTarget } from "../theme";
import { contrastRatio } from "../theme/contrast";

const AA_TEXT = 4.5;
const AA_NON_TEXT = 3;

describe("contrastRatio", () => {
  test("black on white is 21:1", () => {
    expect(contrastRatio("#000000", "#FFFFFF")).toBeCloseTo(21, 5);
  });
  test("is symmetric", () => {
    expect(contrastRatio("#1565C0", "#FFFFFF")).toBeCloseTo(contrastRatio("#FFFFFF", "#1565C0"), 10);
  });
  test("rejects non-hex input", () => {
    expect(() => contrastRatio("red", "#FFFFFF")).toThrow();
  });
});

describe.each(Object.keys(palettes))("%s palette", name => {
  const c = palettes[name];

  const textPairs = [
    ["textPrimary", "surface"],
    ["textPrimary", "background"],
    ["textSecondary", "surface"],
    ["textSecondary", "background"],
    ["textMuted", "surface"],
    ["textMuted", "background"],
    ["placeholder", "surface"],
    ["onPrimary", "primary"],
    ["onPrimary", "primaryPressed"],
    ["primary", "surface"],
    ["primary", "primarySoft"],
    ["dangerText", "dangerSoft"],
    ["textPrimary", "surfaceMuted"],
  ];

  test.each(textPairs)("%s on %s meets AA", (fg, bg) => {
    expect(contrastRatio(c[fg], c[bg])).toBeGreaterThanOrEqual(AA_TEXT);
  });

  test("input outline is visible against the surface", () => {
    expect(contrastRatio(c.borderStrong, c.surface)).toBeGreaterThanOrEqual(AA_NON_TEXT);
  });

  test.each(DECISIONS)("%s decision colours meet AA", key => {
    const d = c.decision[key];
    expect(contrastRatio(d.fg, d.bg)).toBeGreaterThanOrEqual(AA_TEXT);
    expect(contrastRatio(d.onSolid, d.solid)).toBeGreaterThanOrEqual(AA_TEXT);
    // The banner outline and icon disc must stand out from the tinted banner
    expect(contrastRatio(d.border, d.bg)).toBeGreaterThanOrEqual(AA_NON_TEXT);
    expect(contrastRatio(d.solid, d.bg)).toBeGreaterThanOrEqual(AA_NON_TEXT);
  });

  test("the three decisions use three distinct hues", () => {
    const solids = DECISIONS.map(k => c.decision[k].solid);
    expect(new Set(solids).size).toBe(3);
  });

  test("every palette has the same token names as light", () => {
    const shape = obj => Object.keys(obj).sort();
    expect(shape(c)).toEqual(shape(palettes.light));
  });
});

describe("decisionColors", () => {
  test("is case-insensitive", () => {
    expect(decisionColors("use")).toBe(palettes.light.decision.USE);
  });
  test("falls back to INVESTIGATE for unknown keys", () => {
    expect(decisionColors("MAYBE")).toBe(palettes.light.decision.INVESTIGATE);
    expect(decisionColors(undefined)).toBe(palettes.light.decision.INVESTIGATE);
  });
});

test("touch targets are at least 48dp", () => {
  expect(touchTarget).toBeGreaterThanOrEqual(48);
});
