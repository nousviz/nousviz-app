import { describe, it, expect } from "vitest";
import { greeting, isStale, parseApiTime, describePage, stillThere, STALE_AFTER_MS } from "./home";

describe("home page logic", () => {
  it("greets by first name and time of day", () => {
    expect(greeting("Ravi Kumar", 9)).toBe("Good morning, Ravi.");
    expect(greeting("Ravi", 14)).toBe("Good afternoon, Ravi.");
    expect(greeting(null, 20)).toBe("Good evening.");
    expect(greeting("  ", 9)).toBe("Good morning.");
  });

  it("reads the timestamps Postgres sends", () => {
    expect(new Date(parseApiTime("2026-12-16 14:22:24.408475+00")).toISOString()).toBe("2026-12-16T14:22:24.408Z");
    expect(new Date(parseApiTime("2026-12-16T14:22:24Z")).toISOString()).toBe("2026-12-16T14:22:24.000Z");
  });

  it("calls a sync stale after 8 hours, like the API", () => {
    const last = "2026-12-22 04:00:00+00";
    const t = parseApiTime(last);
    expect(isStale(last, t + STALE_AFTER_MS - 1000)).toBe(false);
    expect(isStale(last, t + STALE_AFTER_MS + 1000)).toBe(true);
    expect(isStale(null)).toBe(false);
    expect(isStale("not a date")).toBe(false);
  });

  const plugins = [{ id: "casino-complaints", display_name: "Casino Complaints", icon: "alert-triangle", dashboards: [{ name: "brands", label: "Brands" }] }];
  const appPages = [{ path: "/datasets", title: "Datasets" }];

  it("names pages the way people know them", () => {
    expect(describePage("/plugin/casino-complaints/brands", "Casino Complaints", plugins, appPages))
      .toMatchObject({ title: "Brands", subtitle: "Casino Complaints", kind: "plugin", pluginIcon: "alert-triangle" });
    expect(describePage("/plugin/casino-complaints", "x", plugins, appPages)).toMatchObject({ title: "Casino Complaints", subtitle: "Plugin" });
    expect(describePage("/dashboards/sales", "Sales overview", plugins, appPages)).toMatchObject({ title: "Sales overview", subtitle: "Dashboard" });
    expect(describePage("/datasets", "Datasets", plugins, appPages)).toEqual({ path: "/datasets", kind: "app", title: "Datasets" });
    expect(describePage("/settings/email", "Settings", plugins, appPages)).toMatchObject({ kind: "other", title: "Settings" });
  });

  it("drops recent pages for uninstalled plugins and deleted dashboards", () => {
    expect(stillThere("/plugin/gone/overview", ["casino-complaints"], undefined)).toBe(false);
    expect(stillThere("/plugin/casino-complaints/brands", ["casino-complaints"], undefined)).toBe(true);
    expect(stillThere("/dashboards/old", undefined, ["sales"])).toBe(false);
    expect(stillThere("/dashboards/sales", undefined, ["sales"])).toBe(true);
    // Lists not loaded yet: keep everything.
    expect(stillThere("/plugin/gone/overview", undefined, undefined)).toBe(true);
    expect(stillThere("/datasets", [], [])).toBe(true);
  });
});
