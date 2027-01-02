import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { APP_PAGES, pageTitle } from "./navigation";

const src = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");

/** In-app routes from App.tsx that render a page (redirects left out), as patterns. */
function appRoutes(): RegExp[] {
  const app = src("../App.tsx");
  const patterns: RegExp[] = [];
  for (const m of app.matchAll(/<Route\s+(index|path="([^"]+)")\s+element=\{<(\w+)/g)) {
    if (m[3] === "Navigate" || m[2] === "*") continue;
    const path = m[1] === "index" ? "" : m[2];
    const body = path
      .split("/")
      .map((seg) => (seg === "*" ? ".*" : seg.startsWith(":") ? "[^/]+" : seg))
      .join("/");
    patterns.push(new RegExp(`^/${body}$`));
  }
  return patterns;
}

describe("APP_PAGES", () => {
  it("every page has a route that renders it", () => {
    const routes = appRoutes();
    expect(routes.length).toBeGreaterThan(20);
    const dead = APP_PAGES.filter((p) => !routes.some((r) => r.test(p.path))).map((p) => p.path);
    expect(dead).toEqual([]);
  });

  it("every sidebar link is in the list, so search finds every page the sidebar shows", () => {
    const sidebarPaths = [...src("../components/layout/Sidebar.tsx").matchAll(/\bto="(\/[^"]*)"/g)].map((m) => m[1]);
    expect(sidebarPaths.length).toBeGreaterThan(10);
    const listed = new Set(APP_PAGES.map((p) => p.path));
    expect([...new Set(sidebarPaths)].filter((p) => !listed.has(p))).toEqual([]);
  });

  it("every page can be reached from the sidebar, the top bar or a page's buttons", () => {
    // The Help menu (top bar) holds Docs, API reference and Admin CLI; Install
    // from Git and Build a plugin are buttons on Installed / Marketplace;
    // Datasets is linked from Home (Your data → View all).
    const shell = ["../components/layout/Sidebar.tsx", "../components/layout/Topbar.tsx"].map(src).join("\n");
    const pages = ["../pages/PluginsPage.tsx", "../pages/MarketplacePage.tsx", "../pages/DashboardPage.tsx"].map(src).join("\n");
    const linked = (path: string, text: string) =>
      text.includes(`to="${path}"`) || text.includes(`navigate("${path}")`) || text.includes(`href="${path}"`);
    const unreachable = APP_PAGES.filter((p) => p.path !== "/" && !linked(p.path, shell) && !linked(p.path, pages)).map((p) => p.path);
    expect(unreachable).toEqual([]);
  });

  it("has no duplicate paths", () => {
    const paths = APP_PAGES.map((p) => p.path);
    expect(new Set(paths).size).toBe(paths.length);
  });

  it("the command palette no longer offers the removed Fusions page", () => {
    expect(src("../widgets/CommandPalette.tsx")).not.toContain("/fusions");
  });

  it("the command palette links plugins the way PluginPage routes them", () => {
    // PluginPage routes /plugin/:id/<dashboard name>; there is no /dashboards segment.
    const palette = src("../widgets/CommandPalette.tsx");
    expect(palette).not.toMatch(/\/plugin\/\$\{p\.id\}\/dashboards/);
    expect(palette).toContain("path: `/plugin/${p.id}/${d.name}`");
  });
});

describe("pageTitle", () => {
  const names: Record<string, string> = { "statsdrone-affiliate-scraper": "StatsDrone Affiliate Scraper" };
  const lookup = (id: string) => names[id];

  it.each([
    ["/", "Home"],
    ["/data", "Data Explorer"],
    ["/data/", "Data Explorer"],
    ["/marketplace", "Marketplace"],
    ["/system/jobs", "Jobs"],
    ["/settings/email", "Settings"],
    ["/connections/4/tables/public/users", "Connections"],
    ["/datasets/casino-complaints", "Datasets"],
    ["/plugins/casino-complaints", "Plugin Details"],
    ["/marketplace/casino-complaints", "Plugin Details"],
    ["/dashboards/new", "New Dashboard"],
    ["/dashboards/edit/weekly", "Edit Dashboard"],
    ["/dashboards/weekly", "Dashboards"],
    ["/docs/getting-started", "Docs"],
    ["/fusions", "NousViz"],
  ])("%s → %s", (path, title) => {
    expect(pageTitle(path, lookup)).toBe(title);
  });

  it("names a plugin page after the plugin, not its id", () => {
    expect(pageTitle("/plugin/statsdrone-affiliate-scraper/dashboards", lookup)).toBe("StatsDrone Affiliate Scraper");
  });

  it("falls back to 'Plugin' while the plugin list is loading", () => {
    expect(pageTitle("/plugin/unknown/settings", lookup)).toBe("Plugin");
    expect(pageTitle("/plugin/unknown/settings")).toBe("Plugin");
  });
});
