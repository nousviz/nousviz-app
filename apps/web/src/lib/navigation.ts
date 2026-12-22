/**
 * The app's own pages: one list for the command palette's "Pages" results
 * and for the page title in the top bar.
 *
 * navigation.test.ts checks this list against the router (App.tsx) and the
 * sidebar, so a page that is added, renamed or removed in one place but not
 * the others fails the tests instead of leaving a dead search result.
 */

export interface AppPage {
  path: string;
  title: string;
  section: "Dashboards" | "Plugins" | "Data" | "System" | "Help";
  /** Only users with this permission see the page in search (the sidebar gates it the same way). */
  permission?: string;
  /** Extra search words, e.g. a page's old name. */
  aliases?: string[];
}

export const APP_PAGES: AppPage[] = [
  { path: "/", title: "Home", section: "Dashboards", aliases: ["overview", "launchpad"] },
  { path: "/dashboards", title: "Dashboards", section: "Dashboards" },
  { path: "/alerts", title: "Alerts", section: "Dashboards" },
  { path: "/annotations", title: "Annotations", section: "Dashboards" },

  { path: "/marketplace", title: "Marketplace", section: "Plugins", aliases: ["plugin marketplace"] },
  { path: "/install-plugin", title: "Install Plugin", section: "Plugins" },
  { path: "/plugins", title: "Installed Plugins", section: "Plugins" },
  { path: "/build-a-plugin", title: "Build a Plugin", section: "Plugins" },

  { path: "/data", title: "Data Explorer", section: "Data", aliases: ["explorer", "sources"] },
  { path: "/connections", title: "Connections", section: "Data", aliases: ["database"] },
  { path: "/datasets", title: "Datasets", section: "Data", aliases: ["tables"] },
  { path: "/analytics", title: "Usage Analytics", section: "Data", aliases: ["usage"] },
  { path: "/shares", title: "Shared Links", section: "Data", aliases: ["shares"] },

  { path: "/system/health", title: "System Health", section: "System", aliases: ["status"] },
  { path: "/system/resources", title: "Resources", section: "System", permission: "system.audit" },
  { path: "/system/jobs", title: "Jobs", section: "System", aliases: ["syncs", "runs"] },
  { path: "/system/logs", title: "Logs", section: "System", permission: "system.logs" },
  { path: "/system/permissions", title: "Permissions", section: "System", permission: "system.audit" },
  { path: "/system/users", title: "Users", section: "System", permission: "users.manage" },
  { path: "/settings", title: "Settings", section: "System" },

  { path: "/docs", title: "Docs", section: "Help", aliases: ["documentation"] },
  { path: "/docs/api", title: "API Docs", section: "Help", aliases: ["api reference"] },
  { path: "/admin/cli", title: "Admin CLI", section: "Help", permission: "admin.cli" },
];

/** Titles for pages below a listed one that need their own name. */
const SUB_PAGE_TITLES: { prefix: string; title: string }[] = [
  { prefix: "/plugins/", title: "Plugin Details" },
  { prefix: "/marketplace/", title: "Plugin Details" },
  { prefix: "/dashboards/new", title: "New Dashboard" },
  { prefix: "/dashboards/edit/", title: "Edit Dashboard" },
];

/**
 * The top-bar title for a path. `pluginName` turns a plugin id into its
 * display name for /plugin/:id/... pages.
 */
export function pageTitle(pathname: string, pluginName?: (id: string) => string | undefined): string {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;

  const exact = APP_PAGES.find((p) => p.path === path);
  if (exact) return exact.title;

  const sub = SUB_PAGE_TITLES.find((s) => path.startsWith(s.prefix));
  if (sub) return sub.title;

  if (path.startsWith("/plugin/")) {
    const id = path.split("/")[2] ?? "";
    return pluginName?.(id) || "Plugin";
  }

  // Deepest listed page that contains this one: /settings/email → Settings,
  // /connections/4 → Connections. "/" is skipped: it contains every path.
  const parent = APP_PAGES
    .filter((p) => p.path !== "/" && path.startsWith(p.path + "/"))
    .sort((a, b) => b.path.length - a.path.length)[0];
  return parent?.title ?? "NousViz";
}
