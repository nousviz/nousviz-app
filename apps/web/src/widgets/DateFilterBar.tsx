// The period picker above a dashboard whose widgets use {{date_from}} /
// {{date_to}} (lib/dateFilter.ts). The pick lives in the URL (?period=7d,
// or ?from=2026-11-01&to=2026-11-30 with both days included), so a link
// opens on the same period.
import { useSearchParams } from "react-router-dom";
import { Calendar } from "lucide-react";
import {
  DATE_PRESETS,
  DEFAULT_PRESET,
  addDays,
  isIsoDay,
  isoDay,
  presetRange,
  type DateRange,
} from "@/lib/dateFilter";

export interface DashboardDates {
  range: DateRange;
  preset: string | null;          // null: a custom range
  lastDay: string;                // the range's last day, included
  setPreset: (id: string) => void;
  setCustom: (from: string, lastDay: string) => void;
}

export function useDashboardDates(defaultPreset?: string): DashboardDates {
  const [params, setParams] = useSearchParams();
  const fallback = DATE_PRESETS.some((p) => p.id === defaultPreset) ? defaultPreset! : DEFAULT_PRESET;
  const from = params.get("from");
  const to = params.get("to");
  const period = params.get("period");

  let preset: string | null = DATE_PRESETS.some((p) => p.id === period) ? period : fallback;
  let range = presetRange(preset!);
  if (isIsoDay(from) && isIsoDay(to) && from <= to) {
    preset = null;
    range = { from, to: addDays(to, 1) };
  }

  const update = (fn: (p: URLSearchParams) => void) =>
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      fn(next);
      return next;
    }, { replace: true });

  return {
    range,
    preset,
    lastDay: addDays(range.to, -1),
    setPreset: (id) => update((p) => { p.delete("from"); p.delete("to"); p.set("period", id); }),
    setCustom: (f, last) => update((p) => {
      if (!isIsoDay(f) || !isIsoDay(last)) return;
      const [a, b] = f <= last ? [f, last] : [last, f];
      p.delete("period"); p.set("from", a); p.set("to", b);
    }),
  };
}

function formatDay(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export default function DateFilterBar({ dates }: { dates: DashboardDates }) {
  const { range, preset, lastDay, setPreset, setCustom } = dates;
  const today = isoDay(new Date());
  const button = (active: boolean) =>
    `h-7 px-2.5 rounded text-xs font-body transition-colors ${
      active
        ? "bg-secondary text-foreground"
        : "text-muted-foreground hover:text-foreground hover:bg-secondary/60"
    }`;
  return (
    <div className="flex flex-wrap items-center gap-2 mb-4" role="group" aria-label="Dashboard period">
      <Calendar className="w-3.5 h-3.5 text-muted-foreground" aria-hidden />
      <div className="flex items-center gap-0.5 rounded-md border border-border p-0.5">
        {DATE_PRESETS.map((p) => (
          <button
            key={p.id}
            type="button"
            aria-pressed={preset === p.id}
            onClick={() => setPreset(p.id)}
            className={button(preset === p.id)}
          >
            {p.label}
          </button>
        ))}
      </div>
      <div className="flex items-center gap-1.5">
        <input
          type="date"
          aria-label="From"
          value={range.from}
          max={today}
          onChange={(e) => setCustom(e.target.value, lastDay)}
          className={`h-7 px-2 rounded bg-background border text-xs text-foreground ${
            preset === null ? "border-primary/60" : "border-border"
          }`}
        />
        <span className="text-xs text-muted-foreground">to</span>
        <input
          type="date"
          aria-label="To"
          value={lastDay}
          onChange={(e) => setCustom(range.from, e.target.value)}
          className={`h-7 px-2 rounded bg-background border text-xs text-foreground ${
            preset === null ? "border-primary/60" : "border-border"
          }`}
        />
      </div>
      <span className="text-[11px] text-muted-foreground font-body">
        {formatDay(range.from)} – {formatDay(lastDay)}
      </span>
    </div>
  );
}
