import { beforeEach, describe, expect, it, vi } from "vitest";

const store = new Map<string, string>();
vi.stubGlobal("localStorage", {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
});
vi.stubGlobal("document", { title: "" });

import { INSTANCE_NAME_KEY, formatDocumentTitle, refreshDocumentTitle, setPageTitle } from "./documentTitle";

describe("formatDocumentTitle", () => {
  it.each([
    ["Alerts", "NousViz", "Alerts · NousViz"],
    ["StatsDrone Affiliate Scraper", "Acme BI", "StatsDrone Affiliate Scraper · Acme BI"],
    [undefined, "NousViz", "NousViz — Data Intelligence Platform"],
    ["NousViz", "Acme BI", "Acme BI — Data Intelligence Platform"],
    ["Acme BI", "Acme BI", "Acme BI — Data Intelligence Platform"],
  ])("%s on %s → %s", (page, name, expected) => {
    expect(formatDocumentTitle(page, name)).toBe(expected);
  });
});

describe("setPageTitle / refreshDocumentTitle", () => {
  beforeEach(() => store.clear());

  it("uses NousViz when no instance name is saved", () => {
    setPageTitle("Jobs");
    expect(document.title).toBe("Jobs · NousViz");
  });

  it("keeps the current page when the instance is renamed", () => {
    setPageTitle("Settings");
    store.set(INSTANCE_NAME_KEY, "Acme BI");
    refreshDocumentTitle();
    expect(document.title).toBe("Settings · Acme BI");
  });
});
