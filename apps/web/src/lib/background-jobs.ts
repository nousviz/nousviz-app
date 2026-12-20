/**
 * B350 (v1.2.0): are the scheduler and the jobs worker running?
 *
 * Syncs and alerts are run by processes outside the API. When a server
 * restart does not bring them back, the app stays online and nothing
 * syncs. GET /api/health/background reports it; this module holds the
 * shape of that answer and the wording shown for it, so the banner, the
 * Sync card and the Jobs page say the same thing.
 */

// A relative import: the test runner has no "@/" alias.
import { apiFetch } from "./api";

export interface BackgroundStatus {
  ok: boolean;
  /** False on a database without the heartbeat table: show nothing. */
  known: boolean;
  scheduler_alive: boolean;
  worker_alive: boolean;
  alerts_alive: boolean;
  /** The alert runner ran once and has stopped. Does not change `ok`. */
  alerts_down?: boolean;
  alerts_stopped_at?: string | null;
  alerts_stopped_for_seconds?: number | null;
  down: string[];
  not_reporting: string[];
  /** Jobs-worker processes running now; worker_alive is true when any is. */
  workers_running?: number;
  stopped_at: string | null;
  stopped_for_seconds: number | null;
  queued: number;
  oldest_queued_seconds: number | null;
  checked_at: string;
}

/** Docs page with the "After a server restart" section. */
export const BACKGROUND_JOBS_DOC = "/docs/getting-started";

/** Null when the status cannot be read; callers then show nothing. */
export async function fetchBackgroundStatus(): Promise<BackgroundStatus | null> {
  try {
    const r = await apiFetch("/api/health/background", { cache: "no-store" });
    if (!r.ok) return null;
    return (await r.json()) as BackgroundStatus;
  } catch {
    return null;
  }
}

/** True when a warning should be shown. */
export function backgroundJobsDown(s: BackgroundStatus | null): boolean {
  return !!s && s.known && !s.ok;
}

/** True when only the alert runner has stopped: syncs run, no alert is sent. */
export function alertsOnlyDown(s: BackgroundStatus | null): boolean {
  return !!s && s.known && s.ok && s.alerts_down === true;
}

/** "3 days", "7 hours", "12 minutes", "less than a minute". */
export function durationLabel(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 60) return "less than a minute";
  const units: [number, string][] = [
    [86400, "day"],
    [3600, "hour"],
    [60, "minute"],
  ];
  for (const [size, name] of units) {
    if (seconds >= size) {
      const n = Math.floor(seconds / size);
      return `${n} ${name}${n === 1 ? "" : "s"}`;
    }
  }
  return "less than a minute";
}

/** Local date and time, for "Last seen: …". */
export function lastSeenLabel(iso: string | null | undefined): string {
  if (!iso) return "unknown";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "unknown";
  return d.toLocaleString(undefined, {
    year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

/** What an administrator is told. The steps are rendered beside it. */
export function adminMessage(s: BackgroundStatus): string {
  return (
    "Background jobs are not running, so nothing is syncing and no alerts are sent. " +
    `Last seen: ${lastSeenLabel(s.stopped_at)}.`
  );
}

/** What everyone else is told: no commands and no server detail. */
export function userMessage(s: BackgroundStatus): string {
  return (
    `Data is not updating. Background jobs stopped ${durationLabel(s.stopped_for_seconds)} ago. ` +
    "Please tell your administrator."
  );
}

/** Only the alert runner stopped: what an administrator is told. */
export function adminAlertsMessage(s: BackgroundStatus): string {
  return (
    "The alert runner is not running, so no alerts are sent. Syncs are not affected. " +
    `Last seen: ${lastSeenLabel(s.alerts_stopped_at)}.`
  );
}

/** Only the alert runner stopped: what everyone else is told. */
export function userAlertsMessage(s: BackgroundStatus): string {
  return (
    `Alerts are not being sent. The alert runner stopped ${durationLabel(s.alerts_stopped_for_seconds)} ago. ` +
    "Please tell your administrator."
  );
}
