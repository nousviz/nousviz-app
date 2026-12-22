import { describe, it, expect } from "vitest";
import { addRecentPage, renamePage, isRecordable, RECENT_PAGES_KEPT, type RecentPage } from "./recentPages";

const p = (path: string, title = path): RecentPage => ({ path, title });

describe("recent pages", () => {
  it("puts the latest visit first without duplicates", () => {
    const list = addRecentPage(addRecentPage(addRecentPage([], p("/a")), p("/b")), p("/a"));
    expect(list.map((x) => x.path)).toEqual(["/a", "/b"]);
  });

  it(`keeps at most ${RECENT_PAGES_KEPT}`, () => {
    let list: RecentPage[] = [];
    for (let i = 0; i < 20; i++) list = addRecentPage(list, p(`/p${i}`));
    expect(list).toHaveLength(RECENT_PAGES_KEPT);
    expect(list[0].path).toBe("/p19");
  });

  it("keeps a name the page gave itself when it is visited again", () => {
    let list = addRecentPage([], p("/dashboards/sales", "Dashboards"));
    list = renamePage(list, "/dashboards/sales", "Sales overview");
    list = addRecentPage(list, p("/dashboards/sales", "Dashboards"));
    expect(list[0].title).toBe("Sales overview");
  });

  it("lets a later, better top-bar title replace a placeholder", () => {
    let list = addRecentPage([], p("/plugin/x/overview", "Plugin"));
    list = addRecentPage(list, p("/plugin/x/overview", "Casino Complaints"));
    expect(list[0].title).toBe("Casino Complaints");
  });

  it("skips Home and the dashboard editor", () => {
    expect(isRecordable("/")).toBe(false);
    expect(isRecordable("/dashboards/new")).toBe(false);
    expect(isRecordable("/dashboards/edit/sales")).toBe(false);
    expect(isRecordable("/dashboards/sales")).toBe(true);
    expect(isRecordable("/plugin/casino-complaints/overview")).toBe(true);
  });
});
