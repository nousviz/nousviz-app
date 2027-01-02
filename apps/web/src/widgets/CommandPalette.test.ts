import { describe, expect, it } from "vitest";
import { Search } from "lucide-react";
import { orderForDisplay, type SearchResult } from "./CommandPalette";

const r = (id: string, section: string): SearchResult => ({ id, section, icon: Search, title: id });

describe("orderForDisplay", () => {
  it("puts results in the order the list draws them, so Enter opens the highlighted row", () => {
    // How a "hubspot" search collects them: the plugin entry first, then its dashboards.
    const collected = [r("plugin", "Plugins"), r("overview", "Pages"), r("deals", "Pages"), r("doc", "Docs")];
    expect(orderForDisplay(collected).map((x) => x.id)).toEqual(["overview", "deals", "plugin", "doc"]);
  });

  it("keeps the original order within a section", () => {
    const collected = [r("b", "Pages"), r("x", "Help"), r("a", "Pages")];
    expect(orderForDisplay(collected).map((x) => x.id)).toEqual(["b", "a", "x"]);
  });

  it("drops results from a section the list doesn't draw", () => {
    expect(orderForDisplay([r("ghost", "Unknown"), r("home", "Pages")]).map((x) => x.id)).toEqual(["home"]);
  });
});
