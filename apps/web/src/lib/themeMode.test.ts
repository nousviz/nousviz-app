import { describe, it, expect } from "vitest";
import { modeOf, paletteForMode } from "./themeMode";

const known = ["default-light", "default-dark", "sovereign", "aurora", "nord", "gruvbox", "solarized", "paper", "custom"];

describe("light/dark switch", () => {
  it("knows which palettes are light", () => {
    expect(modeOf("paper")).toBe("light");
    expect(modeOf("solarized")).toBe("light");
    expect(modeOf("nord")).toBe("dark");
    expect(modeOf("custom")).toBe("dark");
  });

  it("goes back to the last palette used in that mode", () => {
    expect(paletteForMode("dark", "nord", known)).toBe("nord");
    expect(paletteForMode("light", "paper", known)).toBe("paper");
  });

  it("falls back to the defaults when there is no usable last palette", () => {
    expect(paletteForMode("dark", null, known)).toBe("sovereign");
    expect(paletteForMode("light", undefined, known)).toBe("default-light");
    expect(paletteForMode("dark", "paper", known)).toBe("sovereign"); // wrong mode
    expect(paletteForMode("light", "retired-palette", known)).toBe("default-light"); // no longer exists
  });
});
