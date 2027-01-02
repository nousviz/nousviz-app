/**
 * The logic behind the Home page (pages/DashboardPage.tsx), kept free of
 * React so it can be tested.
 */

/** Same rule as the API's overdue_sync warning (apps/api/src/routes/launchpad.py). */
export const STALE_AFTER_MS = 8 * 60 * 60 * 1000;

export function greeting(name?: string | null, hour = new Date().getHours()): string {
  const part = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const first = name?.trim().split(/\s+/)[0];
  return first ? `${part}, ${first}.` : `${part}.`;
}

/** Postgres sends "2026-12-16 14:22:24.4+00"; Date needs "T" and "+00:00". */
export function parseApiTime(value: string): number {
  return new Date(value.replace(" ", "T").replace(/([+-]\d\d)$/, "$1:00")).getTime();
}

export function isStale(lastSync: string | null | undefined, now = Date.now()): boolean {
  if (!lastSync) return false;
  const t = parseApiTime(lastSync);
  return Number.isFinite(t) && now - t > STALE_AFTER_MS;
}

export interface HomePlugin {
  id: string;
  display_name?: string;
  icon?: string;
  dashboards?: { name: string; label?: string }[];
}

export interface PageAppInfo {
  path: string;
  title: string;
}

export interface DescribedPage {
  path: string;
  title: string;
  subtitle?: string;
  kind: "plugin" | "dashboard" | "app" | "other";
  /** The plugin's manifest icon name, for plugin pages. */
  pluginIcon?: string;
}

/** Name a page the way people know it: a plugin tab by its label, an app page by its title. */
export function describePage(path: string, storedTitle: string, plugins: HomePlugin[], appPages: PageAppInfo[]): DescribedPage {
  const m = path.match(/^\/plugin\/([^/]+)(?:\/([^/]+))?/);
  if (m) {
    const plugin = plugins.find((p) => p.id === m[1]);
    const tab = plugin?.dashboards?.find((d) => d.name === m[2]);
    const pluginName = plugin?.display_name || m[1];
    return {
      path,
      kind: "plugin",
      title: tab ? tab.label || tab.name : pluginName,
      subtitle: tab ? pluginName : "Plugin",
      pluginIcon: plugin?.icon,
    };
  }
  if (path.startsWith("/dashboards/")) return { path, kind: "dashboard", title: storedTitle, subtitle: "Dashboard" };
  const page = appPages.find((p) => p.path === path);
  if (page) return { path, kind: "app", title: page.title };
  return { path, kind: "other", title: storedTitle };
}

/**
 * Drop recent pages that no longer lead anywhere: an uninstalled plugin or a
 * deleted dashboard. A list that hasn't loaded yet (undefined) drops nothing.
 */
export function stillThere(path: string, pluginIds: string[] | undefined, dashboardSlugs: string[] | undefined): boolean {
  const plugin = path.match(/^\/plugin\/([^/]+)/);
  if (plugin && pluginIds) return pluginIds.includes(plugin[1]);
  const dashboard = path.match(/^\/dashboards\/([^/]+)$/);
  if (dashboard && dashboardSlugs) return dashboardSlugs.includes(dashboard[1]);
  return true;
}
