/**
 * One connected database on the Resources tab (P237).
 *
 * Knows no engine by name: it shows the figures the API has and says
 * "not available" for the rest, so a missing figure never reads as zero.
 */

import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Database } from "lucide-react";
import { cn, formatRelativeTime } from "@/lib/utils";

export interface DatabaseFigures {
  version?: string | null;
  uptime_seconds?: number | null;
  memory_used_mb?: number | null;
  memory_limit_mb?: number | null;
  data_size_mb?: number | null;
  disk_total_gb?: number | null;
  disk_free_gb?: number | null;
  queries_running?: number | null;
  queries_limit?: number | null;
  memory_errors?: number | null;
  last_memory_error_at?: string | null;
  refused_busy?: number | null;
  temp_written_mb?: number | null;
  largest_tables?: { name: string; size_mb?: number | null; rows?: number | null }[];
}
export interface DatabaseStat {
  id: string;
  name: string;
  engine: string;
  engine_label: string;
  on_this_server: boolean;
  state: string;
  reason?: string | null;
  resources?: DatabaseFigures | null;
}

const size = (mb: number) => (mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${Math.round(mb)} MB`);
const has = (v: number | null | undefined): v is number => v !== null && v !== undefined;

function since(seconds: number): string {
  const d = Math.floor(seconds / 86400), h = Math.floor(seconds / 3600);
  if (d > 0) return `${d} ${d === 1 ? "day" : "days"}`;
  return h > 0 ? `${h} ${h === 1 ? "hour" : "hours"}` : `${Math.max(1, Math.floor(seconds / 60))} min`;
}

function Figure({ label, value, sub, pct, tone }: {
  label: string; value: string | null; sub?: string; pct?: number | null; tone?: "bad" | "warn";
}) {
  const colour = tone === "bad" ? "text-danger-foreground" : tone === "warn" ? "text-warning-foreground" : "text-foreground";
  return (
    <div className="min-w-0">
      <p className="text-meta text-muted-foreground">{label}</p>
      {value === null
        ? <p className="text-xs text-muted-foreground mt-1">Not available</p>
        : <p className={cn("text-sm font-semibold mt-0.5", colour)}>{value}</p>}
      {value !== null && has(pct) && (
        <div className="h-1 rounded-full bg-secondary mt-1 overflow-hidden" aria-hidden="true">
          <div className={cn("h-full", tone === "bad" ? "bg-red-500" : tone === "warn" ? "bg-amber-500" : "bg-emerald-500")}
               style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
        </div>
      )}
      {value !== null && sub && <p className="text-meta text-muted-foreground mt-0.5">{sub}</p>}
    </div>
  );
}

export default function DatabaseCard({ db }: { db: DatabaseStat }) {
  const [open, setOpen] = useState(false);
  const r = db.resources;
  const memPct = r && has(r.memory_used_mb) && has(r.memory_limit_mb) ? (r.memory_used_mb / r.memory_limit_mb) * 100 : null;
  const diskPct = r && has(r.disk_free_gb) && has(r.disk_total_gb) && r.disk_total_gb > 0 ? (1 - r.disk_free_gb / r.disk_total_gb) * 100 : null;
  const level = (pct: number | null, warn: number, bad: number) => (pct === null ? undefined : pct >= bad ? "bad" as const : pct >= warn ? "warn" as const : undefined);
  const started = r && has(r.uptime_seconds) ? `since it started, ${since(r.uptime_seconds)} ago` : "since it started";
  const tables = r?.largest_tables ?? [];

  return (
    <div className="border border-border rounded-lg p-3 space-y-3" data-testid="database-card">
      <div className="flex items-center gap-2 flex-wrap">
        <Database className="w-3.5 h-3.5 text-muted-foreground" />
        <h3 className="text-sm font-semibold text-foreground">{db.name}</h3>
        <span className="text-meta text-muted-foreground">
          {db.engine_label}{r?.version ? ` ${r.version}` : ""} · {db.on_this_server ? "on this server" : "on another server"}
        </span>
      </div>
      {!r ? (
        <p className="text-xs text-warning-foreground flex items-center gap-1.5">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />{db.reason ?? "No figures."}
        </p>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <Figure label="Memory" value={has(r.memory_used_mb) ? size(r.memory_used_mb) : null} pct={memPct} tone={level(memPct, 80, 95)}
                    sub={has(r.memory_limit_mb) ? `of ${size(r.memory_limit_mb)} allowed` : "no limit reported"} />
            <Figure label="Ran out of memory" value={has(r.memory_errors) ? `${r.memory_errors.toLocaleString()} ${r.memory_errors === 1 ? "time" : "times"}` : null}
                    tone={has(r.memory_errors) && r.memory_errors > 0 ? "warn" : undefined}
                    sub={r.last_memory_error_at ? `last ${formatRelativeTime(r.last_memory_error_at)}` : started} />
            <Figure label="Refused as busy" value={has(r.refused_busy) ? `${r.refused_busy.toLocaleString()} ${r.refused_busy === 1 ? "time" : "times"}` : null} sub={started} />
            <Figure label="Running now" value={has(r.queries_running) ? String(r.queries_running) : null}
                    sub={has(r.queries_limit) ? `of ${r.queries_limit.toLocaleString()} at most` : undefined} />
            <Figure label="Data size" value={has(r.data_size_mb) ? size(r.data_size_mb) : null}
                    sub={has(r.temp_written_mb) && r.temp_written_mb > 0 ? `${size(r.temp_written_mb)} written to temporary files` : undefined} />
            <Figure label="Disk free" value={has(r.disk_free_gb) ? size(r.disk_free_gb * 1024) : null} pct={diskPct} tone={level(diskPct, 85, 95)}
                    sub={has(r.disk_total_gb) ? `of ${size(r.disk_total_gb * 1024)}` : undefined} />
          </div>
          {has(r.memory_errors) && r.memory_errors > 0 && (
            <p className="text-meta text-muted-foreground">{`Both counts run ${started}. One query can count more than once.`}</p>
          )}
          {tables.length > 0 && (
            <div>
              <button type="button" onClick={() => setOpen(o => !o)} aria-expanded={open}
                      className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors">
                {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}Largest tables
              </button>
              {open && (
                <table className="mt-2 text-xs w-full max-w-2xl">
                  <thead><tr className="text-left text-muted-foreground"><th className="font-medium py-1 pr-3">Table</th>
                    <th className="font-medium py-1 pr-3 text-right">Size</th><th className="font-medium py-1 text-right">Rows</th></tr></thead>
                  <tbody>{tables.map(t => (
                    <tr key={t.name} className="border-t border-border/50">
                      <td className="py-1 pr-3 font-mono-deck break-all">{t.name}</td>
                      <td className="py-1 pr-3 text-right">{has(t.size_mb) ? size(t.size_mb) : "—"}</td>
                      <td className="py-1 text-right">{has(t.rows) ? t.rows.toLocaleString() : "—"}</td>
                    </tr>))}</tbody>
                </table>)}
            </div>)}
        </>)}
    </div>
  );
}
