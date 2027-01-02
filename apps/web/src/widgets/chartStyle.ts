/**
 * Shared Recharts styling for ChartWidget and GlowChart, from the theme so
 * charts read in light and dark palettes alike. Gridlines used to be white
 * at 5% (ChartWidget) or the border colour at 40% (GlowChart), which vanish
 * on a light background.
 */

/** Horizontal gridlines only: enough to read values, less clutter. */
export const GRID_PROPS = {
  strokeDasharray: "3 3",
  stroke: "hsl(var(--border))",
  vertical: false,
} as const;

/** Axis labels: 11px is the app's smallest text size. */
export const AXIS_TICK = {
  fontSize: 11,
  fill: "hsl(var(--muted-foreground))",
} as const;

/** The line a line chart's tooltip draws under the pointer. */
export const LINE_CURSOR = { stroke: "hsl(var(--muted-foreground) / 0.35)", strokeWidth: 1 } as const;

/** The band a bar chart's tooltip draws behind the hovered bar. */
export const BAR_CURSOR = { fill: "hsl(var(--muted) / 0.5)" } as const;

const ISO_DATE = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/;

/**
 * An axis label for a category value. SQL dates arrive as ISO strings
 * ("2026-12-07T00:00:00+00:00"), which crowd an axis; they read as
 * "Dec 7", with the year when it isn't this year. A midnight timestamp is
 * a calendar day (what date_trunc gives) and is shown as that day in every
 * timezone; any other time is shown in the viewer's time. Anything that
 * isn't an ISO date is shown as it is.
 */
export function formatAxisLabel(value: unknown, now: Date = new Date()): string {
  if (typeof value !== "string") return String(value ?? "");
  const m = ISO_DATE.exec(value.trim());
  if (!m) return value;
  const [, day, hh, mm, ss] = m;
  const midnight = !hh || (hh === "00" && mm === "00" && (!ss || ss === "00"));
  const d = new Date(midnight ? `${day}T00:00:00Z` : value.trim());
  if (Number.isNaN(d.getTime())) return value;
  const opts: Intl.DateTimeFormatOptions = { month: "short", day: "numeric" };
  if (midnight) opts.timeZone = "UTC";
  else Object.assign(opts, { hour: "numeric", minute: "2-digit" });
  const year = midnight ? d.getUTCFullYear() : d.getFullYear();
  if (year !== now.getFullYear()) opts.year = "numeric";
  return d.toLocaleString("en-US", opts);
}
