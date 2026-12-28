// Date filters on saved dashboards. A widget's SQL may use {{date_from}}
// (the period's first day) and {{date_to}} (the day after its last day):
//   WHERE created_at >= {{date_from}} AND created_at < {{date_to}}
// Each becomes a quoted 'YYYY-MM-DD' literal, which Postgres, MySQL and
// ClickHouse compare with dates and timestamps. The server does the same
// for AI apps (apps/api/src/date_filter.py); keep the two in step.
import { createContext } from "react";

export const DATE_PRESETS = [
  { id: "7d", label: "Last 7 days", days: 7 },
  { id: "30d", label: "Last 30 days", days: 30 },
  { id: "90d", label: "Last 90 days", days: 90 },
  { id: "1y", label: "Last 12 months", days: 365 },
] as const;
export const DEFAULT_PRESET = "30d";

/** The period a dashboard's widgets run for: from inclusive, to exclusive. */
export interface DateRange { from: string; to: string }

const PLACEHOLDER = /'?\{\{\s*date_(from|to)\s*\}\}'?/g;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

export function usesDates(sql: unknown): boolean {
  return typeof sql === "string" && new RegExp(PLACEHOLDER.source).test(sql);
}

/** A local calendar day as YYYY-MM-DD. */
export function isoDay(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

export function addDays(day: string, n: number): string {
  const [y, m, d] = day.split("-").map(Number);
  return isoDay(new Date(y, m - 1, d + n));
}

export function isIsoDay(s: unknown): s is string {
  if (typeof s !== "string" || !ISO_DAY.test(s)) return false;
  return addDays(s, 0) === s;            // a real date: 2026-02-31 isn't
}

export function presetRange(preset: string, today: Date = new Date()): DateRange {
  const p = DATE_PRESETS.find((x) => x.id === preset) ?? DATE_PRESETS.find((x) => x.id === DEFAULT_PRESET)!;
  const t = isoDay(today);
  return { from: addDays(t, -(p.days - 1)), to: addDays(t, 1) };
}

/** `sql` with its date placeholders filled in. Only YYYY-MM-DD days go in. */
export function applyDates(sql: string, range: DateRange): string {
  if (!usesDates(sql)) return sql;
  const safe = isIsoDay(range.from) && isIsoDay(range.to) ? range : presetRange(DEFAULT_PRESET);
  return sql.replace(PLACEHOLDER, (_m, which: string) => `'${which === "from" ? safe.from : safe.to}'`);
}

/** The period picked above the dashboard; widgets outside one use the default. */
export const DashboardDatesContext = createContext<DateRange | null>(null);
