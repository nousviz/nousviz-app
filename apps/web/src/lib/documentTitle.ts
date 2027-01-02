/**
 * The browser tab title: "<page> · <instance name>", e.g. "Alerts · NousViz",
 * so several open tabs can be told apart. Home and unnamed pages keep the
 * full "<instance name> — Data Intelligence Platform".
 *
 * New share links take their title from document.title (ShareButton), so
 * they are named after the page they share too.
 */

export const INSTANCE_NAME_KEY = "nousviz:instance_name";

let currentPage: string | undefined;

export function instanceName(): string {
  return localStorage.getItem(INSTANCE_NAME_KEY)?.trim() || "NousViz";
}

export function formatDocumentTitle(page: string | undefined, name: string): string {
  if (!page || page === name || page === "NousViz") return `${name} — Data Intelligence Platform`;
  return `${page} · ${name}`;
}

/** Called by the top bar on every navigation; undefined means Home or a page with no name. */
export function setPageTitle(page: string | undefined): void {
  currentPage = page;
  document.title = formatDocumentTitle(page, instanceName());
}

/** Re-apply the title after the instance name changes, keeping the current page. */
export function refreshDocumentTitle(): void {
  document.title = formatDocumentTitle(currentPage, instanceName());
}
