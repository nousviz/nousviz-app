/**
 * Data guide (P233 section G) — what an installed plugin says about its
 * data, read from GET /api/catalog/plugins/:plugin.
 *
 * Two views of the same entry:
 *   - "Using the data": what you can ask (golden questions by verdict),
 *     key numbers (metrics), tables with freshness and columns, and what
 *     the data does not hold.
 *   - "Building the plugin": the semantic score by area, what to add next,
 *     problems in the files, and "Test now" (read-only data tests and a
 *     comparison of described columns with the live ones).
 *
 * Core computes all of it from the plugin's own files on this install.
 * Nothing here is stored or sent anywhere.
 */
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle, BookOpen, CheckCircle2, CircleDashed, Clock, Database, ExternalLink,
  HelpCircle, Loader2, Play, Ruler, Search, XCircle,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApiQuery } from "@/hooks/useApiQuery";
import { cn, formatNumber } from "@/lib/utils";

// ── Shapes (nousviz_sdk/schemas/inventory.schema.json) ───────────────

interface GuideColumn { name: string; description: string; unit?: string; dimension?: string; sensitive?: boolean }
interface GuideDataset {
  name: string; label: string; db: string; semantic_type: string; grain: string;
  description: string; freshness_note: string; tests?: Record<string, unknown>; columns: GuideColumn[];
}
interface GuideMetric {
  id: string; label: string; description: string; sql: string; formula: string; table: string;
  unit: string; caveat: string; certified: boolean; same_as: string; differs: string;
}
interface GuideQuestion {
  id: string; question: string; audience: string[]; verdict: string; data: string[]; missing: string;
  key_points: string[]; metric: string[]; valid: boolean;
}
interface ScoreItem { area: string; got: number; max: number; why: string; todo: string[] }
interface Guide {
  scored_with: string;
  plugin: { name: string; version: string; display_name?: string };
  tier?: string | null;
  answer_standard: string[];
  datasets: GuideDataset[];
  metrics: GuideMetric[];
  questions: GuideQuestion[];
  context: { purpose?: string; rules?: unknown; glossary?: unknown; not_in_this_data?: unknown[] };
  score: { total: number; areas: Record<string, [number, number]>; items: ScoreItem[] };
  gaps: { area: string; todo: string; points: number }[];
  problems: { level: string; file: string; path: string; message: string; fix?: string }[];
  error?: string;
}
interface TestResult { table: string; test: string; db?: string; passed: boolean | null; failing_rows: number | null; error?: string }
interface Checks {
  ran_at: string; engines: Record<string, string>; tests: TestResult[];
  passed: number; failed: number; not_run: number;
  drift: { undescribed?: string[]; missing_in_database?: string[]; missing_tables?: string[] };
  not_checked: string[];
}

export interface SemanticSummary {
  id: string; score: number; scored_with: string; questions: number; metrics: number;
  tables: number; columns: number; columns_described: number;
}

// ── Score chip: shared with the marketplace card and the Datasets page ──

function scoreTone(score: number): string {
  if (score >= 80) return "bg-green-500/15 text-success-foreground";
  if (score >= 50) return "bg-yellow-500/10 text-warning-foreground";
  return "bg-secondary text-muted-foreground";
}

export function SemanticScoreChip({ score, scoredWith, className }: { score: number; scoredWith?: string; className?: string }) {
  return (
    <span
      className={cn("inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full font-mono-deck whitespace-nowrap", scoreTone(score), className)}
      title={`Semantic score ${score} out of 100: how well this plugin explains its data to people and agents.${scoredWith ? ` Scored on this install with SDK ${scoredWith}.` : ""}`}
    >
      <Ruler className="w-2.5 h-2.5" /> Semantic score {score}
    </span>
  );
}

/** Score and counts for every installed plugin the user can access, by slug. */
export function useSemanticSummaries(): Record<string, SemanticSummary> {
  const { data } = useApiQuery<{ plugins: SemanticSummary[] }>(["catalog", "summary"], "/api/catalog", { retry: false });
  return useMemo(() => Object.fromEntries((data?.plugins ?? []).map((p) => [p.id, p])), [data]);
}

// ── Small pieces ─────────────────────────────────────────────────────

const VERDICTS: { key: string; label: string; hint: string; tone: string }[] = [
  { key: "answerable", label: "Answered from this data", hint: "The data holds everything the answer needs.", tone: "text-success-foreground" },
  { key: "partly", label: "Partly answered", hint: "Part of the answer is here; the rest is named as missing.", tone: "text-warning-foreground" },
  { key: "other_data", label: "Needs other data", hint: "The answer lives in another plugin or source.", tone: "text-info-foreground" },
  { key: "planned", label: "Planned", hint: "The data isn't collected yet.", tone: "text-muted-foreground" },
];

function Section({ title, count, children }: { title: string; count?: number; children: React.ReactNode }) {
  return (
    <section className="bg-card rounded-lg border border-border p-5">
      <h3 className="text-xs font-display text-muted-foreground uppercase tracking-wider mb-3">
        {title}{count !== undefined && <span className="ml-2 font-mono-deck normal-case tracking-normal">{count}</span>}
      </h3>
      {children}
    </section>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-muted-foreground font-body">{children}</p>;
}

/** Free-form context (rules, glossary): a string, a list or a mapping. */
function Loose({ value }: { value: unknown }) {
  if (value == null || value === "") return null;
  if (typeof value !== "object") return <span>{String(value)}</span>;
  if (Array.isArray(value)) {
    return <ul className="list-disc pl-5 space-y-1">{value.map((v, i) => <li key={i}><Loose value={v} /></li>)}</ul>;
  }
  return (
    <dl className="space-y-2">
      {Object.entries(value as Record<string, unknown>).map(([k, v]) => (
        <div key={k}>
          <dt className="text-sm text-foreground font-body">{k}</dt>
          <dd className="text-sm text-muted-foreground font-body pl-3"><Loose value={v} /></dd>
        </div>
      ))}
    </dl>
  );
}

function hasContent(value: unknown): boolean {
  if (value == null) return false;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === "object") return Object.keys(value as object).length > 0;
  return String(value).trim() !== "";
}

// ── Using the data ───────────────────────────────────────────────────

function Questions({ guide }: { guide: Guide }) {
  if (guide.questions.length === 0) {
    return (
      <Section title="What you can ask">
        <Empty>No golden questions yet. A plugin lists the questions its data answers in <code className="font-mono-deck text-xs">evals/questions.yaml</code>.</Empty>
      </Section>
    );
  }
  const known = new Set(VERDICTS.map((v) => v.key));
  const groups = [
    ...VERDICTS,
    ...(guide.questions.some((q) => !known.has(q.verdict))
      ? [{ key: "", label: "Other", hint: "The verdict isn't one of the four.", tone: "text-muted-foreground" }] : []),
  ];
  return (
    <Section title="What you can ask" count={guide.questions.length}>
      <div className="space-y-5">
        {groups.map((g) => {
          const qs = guide.questions.filter((q) => (g.key ? q.verdict === g.key : !known.has(q.verdict)));
          if (qs.length === 0) return null;
          return (
            <div key={g.key || "other"}>
              <p className={cn("text-sm font-body mb-1", g.tone)} title={g.hint}>{g.label} <span className="font-mono-deck text-xs">({qs.length})</span></p>
              <div className="divide-y divide-border border border-border rounded-md">
                {qs.map((q) => (
                  <details key={q.id || q.question} className="group px-3 py-2">
                    <summary className="cursor-pointer text-sm text-foreground font-body list-none flex items-start gap-2">
                      <HelpCircle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-muted-foreground" />
                      <span className="flex-1">{q.question}</span>
                      {q.audience.length > 0 && <span className="text-[10px] font-mono-deck text-muted-foreground shrink-0">{q.audience.join(", ")}</span>}
                    </summary>
                    <div className="pl-5 pt-2 space-y-2 text-sm text-muted-foreground font-body">
                      {q.key_points.length > 0 && (
                        <div>
                          <p className="text-xs uppercase tracking-wider mb-1">A good answer covers</p>
                          <ul className="list-disc pl-5 space-y-0.5">{q.key_points.map((k, i) => <li key={i}>{k}</li>)}</ul>
                        </div>
                      )}
                      {q.missing && <p><span className="text-warning-foreground">Missing:</span> {q.missing}</p>}
                      {q.data.length > 0 && (
                        <p className="flex flex-wrap gap-1 items-center">
                          <span className="text-xs">Uses</span>
                          {q.data.map((d) => <code key={d} className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded bg-secondary">{d}</code>)}
                        </p>
                      )}
                      {q.metric.length > 0 && (
                        <p className="flex flex-wrap gap-1 items-center">
                          <span className="text-xs">Key numbers</span>
                          {q.metric.map((m) => <code key={m} className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded bg-secondary">{m}</code>)}
                        </p>
                      )}
                    </div>
                  </details>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      {guide.answer_standard.length > 0 && (
        <details className="mt-4">
          <summary className="cursor-pointer text-xs text-muted-foreground font-body">What every answer should include</summary>
          <ol className="list-decimal pl-5 mt-2 space-y-0.5 text-sm text-muted-foreground font-body">
            {guide.answer_standard.map((a, i) => <li key={i}>{a}</li>)}
          </ol>
        </details>
      )}
    </Section>
  );
}

const METRICS_SHOWN = 8;

function Metrics({ guide }: { guide: Guide }) {
  const [find, setFind] = useState("");
  const [all, setAll] = useState(false);
  if (guide.metrics.length === 0) {
    return <Section title="Key numbers"><Empty>No metrics defined yet.</Empty></Section>;
  }
  const needle = find.trim().toLowerCase();
  const matching = guide.metrics.filter((m) => !needle || `${m.id} ${m.label} ${m.description}`.toLowerCase().includes(needle));
  const shown = all || needle ? matching : matching.slice(0, METRICS_SHOWN);
  return (
    <Section title="Key numbers" count={guide.metrics.length}>
      {guide.metrics.length > METRICS_SHOWN && (
        <div className="relative mb-3 max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted-foreground" />
          <input
            type="text" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a number..."
            aria-label="Find a key number"
            className="h-8 w-full pl-8 pr-3 rounded-md bg-secondary border border-border text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-primary font-body"
          />
        </div>
      )}
      <div className="divide-y divide-border">
        {shown.map((m) => (
          <div key={m.id} className="py-2.5">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm text-foreground font-body">{m.label}</span>
              <code className="text-[10px] font-mono-deck text-muted-foreground">{m.id}</code>
              {m.unit && <span className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded-full bg-secondary text-muted-foreground">{m.unit}</span>}
              {m.certified && <span className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded-full bg-green-500/15 text-success-foreground" title="One certified SQL expression in metrics.yaml">certified</span>}
            </div>
            {m.description && <p className="text-sm text-muted-foreground font-body mt-0.5">{m.description}</p>}
            {(m.sql || m.formula) && <code className="block text-xs font-mono-deck text-muted-foreground mt-1 break-words">{m.sql || m.formula}</code>}
            {m.caveat && <p className="text-xs text-warning-foreground font-body mt-1">{m.caveat}</p>}
            {m.same_as && <p className="text-xs text-muted-foreground font-body mt-1">Same as <code className="font-mono-deck">{m.same_as}</code>{m.differs ? `; ${m.differs}` : ""}</p>}
          </div>
        ))}
      </div>
      {shown.length === 0 && <Empty>No number matches “{find}”.</Empty>}
      {!all && !needle && matching.length > METRICS_SHOWN && (
        <button onClick={() => setAll(true)} className="mt-2 text-xs text-primary hover:underline font-body">
          Show all {matching.length}
        </button>
      )}
    </Section>
  );
}

function Tables({ guide, pluginId }: { guide: Guide; pluginId: string }) {
  if (guide.datasets.length === 0) {
    return <Section title="Tables"><Empty>This plugin declares no tables.</Empty></Section>;
  }
  return (
    <Section title="Tables" count={guide.datasets.length}>
      <div className="space-y-3">
        {guide.datasets.map((d) => {
          const [lead, ...notes] = (d.description || "").split(/\n\s*\n/);
          const described = d.columns.filter((c) => c.description).length;
          return (
            <div key={d.name} className="border border-border rounded-md p-3">
              <div className="flex items-center gap-2 flex-wrap">
                <Database className="w-3.5 h-3.5 text-info-foreground shrink-0" />
                <span className="text-sm text-foreground font-body">{d.label || d.name}</span>
                <code className="text-[10px] font-mono-deck text-muted-foreground">{d.name}</code>
                {d.db && <span className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded-full bg-secondary text-muted-foreground">{d.db}</span>}
                {d.semantic_type && <span className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded-full bg-secondary text-muted-foreground">{d.semantic_type}</span>}
                {(!d.db || d.db === "postgres") && (
                  <Link to={`/datasets/${pluginId}/${encodeURIComponent(d.name)}`} className="ml-auto inline-flex items-center gap-1 text-xs text-primary hover:underline font-body">
                    View rows <ExternalLink className="w-3 h-3" />
                  </Link>
                )}
              </div>
              {lead ? <p className="text-sm text-muted-foreground font-body mt-1.5">{lead}</p>
                : <p className="text-sm text-muted-foreground/70 font-body mt-1.5 italic">Not described yet.</p>}
              <div className="flex flex-wrap gap-x-4 gap-y-1 mt-1.5 text-xs text-muted-foreground font-body">
                {d.grain && <span>Grain: {d.grain}</span>}
                {d.freshness_note && <span className="inline-flex items-center gap-1"><Clock className="w-3 h-3" /> {d.freshness_note}</span>}
              </div>
              {notes.length > 0 && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs text-muted-foreground font-body">How to read this table</summary>
                  <div className="mt-1 space-y-1.5 text-sm text-muted-foreground font-body">{notes.map((n, i) => <p key={i}>{n}</p>)}</div>
                </details>
              )}
              {d.columns.length > 0 && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs text-muted-foreground font-body">
                    {d.columns.length} column{d.columns.length !== 1 ? "s" : ""}{described < d.columns.length ? `, ${described} described` : ""}
                  </summary>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-sm">
                      <tbody className="divide-y divide-border">
                        {d.columns.map((c) => (
                          <tr key={c.name}>
                            <td className="py-1.5 pr-3 align-top font-mono-deck text-xs text-foreground whitespace-nowrap">{c.name}</td>
                            <td className="py-1.5 pr-3 align-top text-muted-foreground font-body">
                              {c.description || <span className="italic text-muted-foreground/70">Not described yet.</span>}
                            </td>
                            <td className="py-1.5 align-top text-right whitespace-nowrap">
                              {c.unit && <span className="text-[10px] font-mono-deck text-muted-foreground">{c.unit}</span>}
                              {c.sensitive && <span className="ml-1 text-[10px] font-mono-deck px-1.5 py-0.5 rounded-full bg-red-500/15 text-danger-foreground">sensitive</span>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </details>
              )}
            </div>
          );
        })}
      </div>
    </Section>
  );
}

function UserView({ guide, pluginId }: { guide: Guide; pluginId: string }) {
  const notHere = guide.context.not_in_this_data ?? [];
  return (
    <div className="space-y-5">
      <Questions guide={guide} />
      <Metrics guide={guide} />
      <Tables guide={guide} pluginId={pluginId} />
      <Section title="What isn't in this data">
        {notHere.length === 0 ? <Empty>The plugin doesn't say what its data leaves out.</Empty>
          : <div className="text-sm text-muted-foreground font-body"><Loose value={notHere} /></div>}
      </Section>
      {hasContent(guide.context.rules) && (
        <Section title="Rules for reading the data"><div className="text-sm text-muted-foreground font-body"><Loose value={guide.context.rules} /></div></Section>
      )}
      {hasContent(guide.context.glossary) && (
        <Section title="Glossary"><Loose value={guide.context.glossary} /></Section>
      )}
    </div>
  );
}

// ── Building the plugin ──────────────────────────────────────────────

function ScoreByArea({ guide }: { guide: Guide }) {
  const areas = Object.entries(guide.score.areas ?? {});
  if (areas.length === 0) return <Section title="Score by area"><Empty>No score: the plugin's files could not be read.</Empty></Section>;
  return (
    <Section title="Score by area">
      <div className="space-y-4">
        {areas.map(([area, [got, max]]) => (
          <div key={area}>
            <div className="flex items-center justify-between text-sm font-body mb-1">
              <span className="text-foreground">{area}</span>
              <span className="font-mono-deck text-xs text-muted-foreground">{got} / {max}</span>
            </div>
            <div className="h-1.5 rounded-full bg-secondary overflow-hidden" role="img" aria-label={`${area}: ${got} of ${max} points`}>
              <div className={cn("h-full rounded-full", got >= max ? "bg-green-500/70" : "bg-primary/70")} style={{ width: `${max ? Math.min(100, (got / max) * 100) : 0}%` }} />
            </div>
            <ul className="mt-1.5 space-y-0.5">
              {guide.score.items.filter((i) => i.area === area).map((i, n) => (
                <li key={n} className="flex items-start gap-1.5 text-xs text-muted-foreground font-body">
                  {i.got >= i.max ? <CheckCircle2 className="w-3 h-3 mt-0.5 shrink-0 text-success-foreground" /> : <CircleDashed className="w-3 h-3 mt-0.5 shrink-0" />}
                  <span className="flex-1">{i.why}</span>
                  <span className="font-mono-deck shrink-0">{i.got}/{i.max}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </Section>
  );
}

const GAPS_SHOWN = 10;

function NextFixes({ guide }: { guide: Guide }) {
  const [all, setAll] = useState(false);
  const shown = all ? guide.gaps : guide.gaps.slice(0, GAPS_SHOWN);
  return (
    <Section title="Next fixes" count={guide.gaps.length}>
      {guide.gaps.length === 0 ? <Empty>Nothing to add: every scored item has full marks.</Empty> : (
        <>
          <ul className="divide-y divide-border">
            {shown.map((g, i) => (
              <li key={i} className="py-1.5 flex items-start gap-3 text-sm font-body">
                <span className="font-mono-deck text-xs text-success-foreground w-12 shrink-0 text-right">+{g.points}</span>
                <span className="flex-1 text-foreground">{g.todo}</span>
                <span className="text-[10px] font-mono-deck text-muted-foreground shrink-0">{g.area}</span>
              </li>
            ))}
          </ul>
          {!all && guide.gaps.length > GAPS_SHOWN && (
            <button onClick={() => setAll(true)} className="mt-2 text-xs text-primary hover:underline font-body">Show all {guide.gaps.length}</button>
          )}
        </>
      )}
    </Section>
  );
}

function Problems({ guide }: { guide: Guide }) {
  if (guide.problems.length === 0) return null;
  // Errors first. A schema message such as "is required" reads with its path.
  const problems = [...guide.problems].sort((a, b) => Number(b.level === "error") - Number(a.level === "error"));
  const say = (p: Guide["problems"][number]) =>
    p.path && /^(is|must|needs|does)\b/.test(p.message) ? `${p.path} ${p.message}` : p.message;
  return (
    <Section title="Problems in the files" count={guide.problems.length}>
      <ul className="divide-y divide-border">
        {problems.map((p, i) => (
          <li key={i} className="py-2 text-sm font-body">
            <div className="flex items-start gap-2">
              {p.level === "error" ? <XCircle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-danger-foreground" /> : <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-warning-foreground" />}
              <div className="min-w-0">
                <p className="text-foreground">{say(p)}</p>
                <p className="text-xs text-muted-foreground font-mono-deck break-all">{p.file}{p.path ? ` · ${p.path}` : ""}</p>
                {p.fix && <p className="text-xs text-muted-foreground mt-0.5">Fix: {p.fix}</p>}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function TestNow({ pluginId, guide }: { pluginId: string; guide: Guide }) {
  const [running, setRunning] = useState(false);
  const [checks, setChecks] = useState<Checks | null>(null);
  const [error, setError] = useState<string | null>(null);
  const declared = guide.datasets.reduce((n, d) => n + Object.keys(d.tests ?? {}).length, 0);

  const run = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await apiFetch(`/api/catalog/plugins/${pluginId}/test`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body.detail === "string" ? body.detail : `The tests could not run (HTTP ${res.status}).`);
      }
      setChecks(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "The tests could not run.");
    } finally {
      setRunning(false);
    }
  };

  const drift = checks?.drift ?? {};
  const driftRows: [string, string[]][] = [
    ["In the database, not described", drift.undescribed ?? []],
    ["Described, not in the database", drift.missing_in_database ?? []],
    ["Declared tables the database doesn't have", drift.missing_tables ?? []],
    ["Not checked: the database could not be reached", checks?.not_checked ?? []],
  ];

  return (
    <Section title="Test now">
      <p className="text-sm text-muted-foreground font-body mb-3">
        Runs this plugin's data tests against the data on this install and compares the described columns with the live ones.
        Read-only: it changes nothing and stores nothing.
        {declared === 0 && " The plugin has no data tests yet, so only the columns are compared."}
      </p>
      <button
        onClick={run} disabled={running}
        className="inline-flex items-center gap-2 h-8 px-3 rounded-md bg-primary text-primary-foreground text-xs font-body hover:opacity-90 disabled:opacity-60"
      >
        {running ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
        {running ? "Testing…" : checks ? "Test again" : "Test now"}
      </button>
      {error && <p className="mt-3 text-sm text-danger-foreground font-body" role="alert">{error}</p>}
      {checks && (
        <div className="mt-4 space-y-4" aria-live="polite">
          <p className="text-sm font-body text-foreground">
            {checks.tests.length === 0 ? "No data tests to run." : (
              <>
                {checks.passed} passed
                {checks.failed > 0 && <span className="text-danger-foreground"> · {checks.failed} failed</span>}
                {checks.not_run > 0 && <span className="text-warning-foreground"> · {checks.not_run} could not run</span>}
              </>
            )}
            <span className="text-xs text-muted-foreground"> · {new Date(checks.ran_at).toLocaleTimeString()}</span>
          </p>
          {checks.tests.length > 0 && (
            <div className="overflow-x-auto border border-border rounded-md">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-muted-foreground uppercase tracking-wider">
                    <th className="px-3 py-2 font-semibold">Result</th>
                    <th className="px-3 py-2 font-semibold">Table</th>
                    <th className="px-3 py-2 font-semibold">Test</th>
                    <th className="px-3 py-2 font-semibold text-right">Rows that break it</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {checks.tests.map((t, i) => (
                    <tr key={i}>
                      <td className="px-3 py-1.5 whitespace-nowrap">
                        {t.passed === true && <span className="inline-flex items-center gap-1 text-success-foreground"><CheckCircle2 className="w-3.5 h-3.5" /> Passed</span>}
                        {t.passed === false && <span className="inline-flex items-center gap-1 text-danger-foreground"><XCircle className="w-3.5 h-3.5" /> Failed</span>}
                        {t.passed === null && <span className="inline-flex items-center gap-1 text-warning-foreground"><AlertTriangle className="w-3.5 h-3.5" /> Not run</span>}
                      </td>
                      <td className="px-3 py-1.5 font-mono-deck text-xs text-foreground">{t.table}</td>
                      <td className="px-3 py-1.5 font-mono-deck text-xs text-muted-foreground">
                        {t.test}{t.error && <span className="block font-body text-warning-foreground">{t.error}</span>}
                      </td>
                      <td className="px-3 py-1.5 text-right font-mono-deck text-xs">{t.failing_rows != null ? formatNumber(t.failing_rows) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {driftRows.every(([, items]) => items.length === 0) ? (
            <p className="text-sm text-muted-foreground font-body inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-success-foreground" /> The described columns match the database.
            </p>
          ) : driftRows.filter(([, items]) => items.length > 0).map(([label, items]) => (
            <div key={label}>
              <p className="text-sm text-foreground font-body">{label} <span className="font-mono-deck text-xs text-muted-foreground">({items.length})</span></p>
              <p className="flex flex-wrap gap-1 mt-1">
                {items.map((x) => <code key={x} className="text-[10px] font-mono-deck px-1.5 py-0.5 rounded bg-secondary text-muted-foreground">{x}</code>)}
              </p>
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function BuilderView({ guide, pluginId }: { guide: Guide; pluginId: string }) {
  return (
    <div className="space-y-5">
      <ScoreByArea guide={guide} />
      <NextFixes guide={guide} />
      <Problems guide={guide} />
      <TestNow pluginId={pluginId} guide={guide} />
      <p className="text-xs text-muted-foreground font-body">
        The same score, from the plugin's folder:{" "}
        <code className="font-mono-deck">python -m nousviz_sdk.semantics score &lt;plugin-dir&gt;</code>
      </p>
    </div>
  );
}

// ── The guide ────────────────────────────────────────────────────────

type View = "use" | "build";

export function DataGuide({ pluginId }: { pluginId: string }) {
  const [params, setParams] = useSearchParams();
  const view: View = params.get("view") === "build" ? "build" : "use";
  const { data: guide, isLoading, error } = useApiQuery<Guide>(
    ["catalog", "guide", pluginId], `/api/catalog/plugins/${pluginId}`, { retry: false },
  );

  const setView = (v: View) => {
    const next = new URLSearchParams(params);
    if (v === "use") next.delete("view"); else next.set("view", v);
    setParams(next, { replace: true });
  };

  if (isLoading) return <div className="py-16 text-center text-sm text-muted-foreground font-body">Loading the data guide…</div>;
  if (error || !guide) {
    return (
      <div className="py-16 text-center border border-dashed border-border rounded-lg">
        <BookOpen className="w-8 h-8 text-muted-foreground mx-auto mb-3" />
        <p className="text-sm text-muted-foreground font-body">
          No data guide for “{pluginId}”. The plugin isn't installed, or you don't have access to it.
        </p>
      </div>
    );
  }

  const noData = guide.datasets.length === 0 && guide.questions.length === 0 && guide.metrics.length === 0;
  const columns = guide.datasets.flatMap((d) => d.columns);
  const stats: [string, string][] = [
    ["Questions", String(guide.questions.length)],
    ["Key numbers", String(guide.metrics.length)],
    ["Tables", String(guide.datasets.length)],
    ["Columns described", `${columns.filter((c) => c.description).length} / ${columns.length}`],
  ];

  return (
    <div className="max-w-[980px] space-y-5">
      <div className="bg-card rounded-lg border border-border p-5">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div className="min-w-0">
            <h2 className="font-display text-lg text-foreground">{guide.plugin.display_name || pluginId}: data guide</h2>
            <p className="text-xs text-muted-foreground font-mono-deck mt-0.5">
              {guide.plugin.version && <>v{guide.plugin.version} · </>}from the plugin's own files on this install
            </p>
            {guide.context.purpose && <p className="text-sm text-muted-foreground font-body mt-2 max-w-[640px]">{guide.context.purpose}</p>}
          </div>
          <div className="text-right shrink-0">
            <p className="font-display text-3xl text-foreground leading-none">
              {guide.score.total}<span className="text-sm text-muted-foreground"> / 100</span>
            </p>
            <p className="text-xs text-muted-foreground font-body mt-1" title="How well this plugin explains its data to people and agents, from its files.">
              Semantic score
            </p>
            <p className="text-[10px] text-muted-foreground font-mono-deck">scored with SDK {guide.scored_with}</p>
          </div>
        </div>
        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 pt-4 border-t border-border">
          {stats.map(([label, value]) => (
            <div key={label}>
              <dt className="text-[10px] text-muted-foreground uppercase tracking-wider font-body">{label}</dt>
              <dd className="font-mono-deck text-sm text-foreground">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      {guide.error && (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive font-body" role="alert">
          This plugin's description files could not be read ({guide.error}), so the guide is empty.
        </div>
      )}
      {!guide.error && (noData || guide.score.total === 0) && (
        <div className="rounded-md border border-border bg-secondary/40 p-3 text-sm text-muted-foreground font-body">
          {noData
            ? "This plugin has no tables of its own, so there is nothing to describe and its score is 0."
            : "This plugin doesn't describe its data yet, so its score is 0 and it has no golden questions. It works as before."}
        </div>
      )}

      <div className="flex items-center gap-1" role="tablist" aria-label="Data guide view">
        {([["use", "Using the data"], ["build", "Building the plugin"]] as [View, string][]).map(([key, label]) => (
          <button
            key={key} role="tab" aria-selected={view === key} onClick={() => setView(key)}
            className={cn("px-3 py-1.5 rounded-md text-xs font-body transition-colors",
              view === key ? "bg-primary text-primary-foreground" : "bg-secondary text-muted-foreground hover:text-foreground")}
          >
            {label}
          </button>
        ))}
      </div>

      {view === "use" ? <UserView guide={guide} pluginId={pluginId} /> : <BuilderView guide={guide} pluginId={pluginId} />}
    </div>
  );
}

export default DataGuide;
