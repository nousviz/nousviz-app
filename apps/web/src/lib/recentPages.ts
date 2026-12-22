/**
 * Recently visited pages, for the search palette (Ctrl/Cmd+K). Kept in this
 * browser's localStorage, one list per signed-in user, newest first. Only
 * the path and a title are stored, never page content.
 */

export interface RecentPage {
  path: string;
  title: string;
  /** The page named itself (see nameRecentPage); the top bar's generic
   *  title must not overwrite that. */
  named?: boolean;
}

const KEY_PREFIX = "nousviz:recent-pages:";
export const RECENT_PAGES_KEPT = 8;

/** Pages not worth going back to: Home is one click away, and the forms
 *  for a new or edited dashboard are mid-task screens. */
export function isRecordable(path: string): boolean {
  return path !== "/" && !path.startsWith("/dashboards/new") && !path.startsWith("/dashboards/edit/");
}

/**
 * Put `page` at the front. If the page named itself on an earlier visit (a
 * dashboard's own name rather than the top bar's "Dashboards"), that name is
 * kept; otherwise the newer title wins (a plugin page is "Plugin" until the
 * plugin list has loaded).
 */
export function addRecentPage(list: RecentPage[], page: RecentPage, max = RECENT_PAGES_KEPT): RecentPage[] {
  const existing = list.find((p) => p.path === page.path);
  const entry = existing?.named ? existing : page;
  return [entry, ...list.filter((p) => p.path !== page.path)].slice(0, max);
}

export function renamePage(list: RecentPage[], path: string, title: string): RecentPage[] {
  return list.map((p) => (p.path === path ? { ...p, title, named: true } : p));
}

// ── Storage ──────────────────────────────────────────────────────────

function read(userId: string): RecentPage[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY_PREFIX + userId) || "[]");
    return Array.isArray(raw)
      ? raw.filter((p): p is RecentPage => typeof p?.path === "string" && typeof p?.title === "string").slice(0, RECENT_PAGES_KEPT)
      : [];
  } catch {
    return [];
  }
}

function write(userId: string, list: RecentPage[]): void {
  try {
    localStorage.setItem(KEY_PREFIX + userId, JSON.stringify(list));
  } catch {
    /* storage full or blocked: recent pages are a convenience */
  }
}

export function readRecentPages(userId: string | undefined): RecentPage[] {
  return userId ? read(userId) : [];
}

export function recordRecentPage(userId: string | undefined, page: RecentPage): void {
  if (!userId || !isRecordable(page.path)) return;
  write(userId, addRecentPage(read(userId), page));
}

/** Let a page give its entry a better name once it knows it. */
export function nameRecentPage(userId: string | undefined, path: string, title: string): void {
  if (!userId || !title) return;
  write(userId, renamePage(read(userId), path, title));
}
