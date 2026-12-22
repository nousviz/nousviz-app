import { apiFetch } from "@/lib/api";
import { useState, useEffect, useCallback, useRef } from "react";
import { Link } from "react-router-dom";
import { useBootCoordinator } from "@/components/layout/BootCoordinator";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  Database, Plug, Bell, RefreshCw,
  CheckCircle2, AlertTriangle, XCircle,
  ArrowRight, Activity, Clock, Shield,
  LayoutDashboard, Store, Settings, BookOpen, Link2, ChevronDown, Plus,
} from "lucide-react";
import { cn, formatRelativeTime, formatAbsoluteTime, formatStatus } from "@/lib/utils";
import {
  evaluateChecks,
  summarize,
  labelForLevel,
  countByStatus,
  type HealthData,
  type ConfigData,
} from "@/lib/health-checks";
import { buttonVariants } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { useApiQuery } from "@/hooks/useApiQuery";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useCompactNumbers, fmtNumber } from "@/hooks/useCompactNumbers";
import { readRecentPages } from "@/lib/recentPages";
import { APP_PAGES, type AppPage } from "@/lib/navigation";
import { resolveIcon } from "@/lib/pluginIcons";
import { greeting, isStale, describePage, stillThere, type HomePlugin, type DescribedPage } from "@/lib/home";

// ── Types ────────────────────────────────────────────────────────────

interface LaunchpadData {
  recent_activity: ActivityEvent[];
  recent_data_changes: DataChange[];
  alerts_summary: AlertsSummary;
  health_snapshot: { level: string; checks: { id: string; status: string; label: string; detail: string }[]; version: string; created_at: string } | null;
  needs_attention: AttentionItem[];
  stats: { annotations?: number; fusions?: number; active_shares?: number };
}

interface ActivityEvent {
  action: string;
  page_path: string | null;
  plugin_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
  user_name: string | null;
}

interface DataChange {
  plugin_id: string;
  display_name?: string;
  last_sync: string | null;
  total_rows?: number;
  tables?: number;
}

interface AlertsSummary {
  total: number;
  enabled: number;
  triggered_24h: number;
  recent_triggers: { alert_name: string; plugin_id: string; triggered_at: string }[];
}

interface AttentionItem {
  type: string;
  severity: string;
  message: string;
  plugin_id?: string;
  share_id?: string;
  last_sync?: string;
  expires_at?: string;
}

// ── Helpers ──────────────────────────────────────────────────────────

function StatusIcon({ status }: { status: string }) {
  if (status === "pass") return <CheckCircle2 className="w-3.5 h-3.5 text-success-foreground shrink-0" />;
  if (status === "warn") return <AlertTriangle className="w-3.5 h-3.5 text-warning-foreground shrink-0" />;
  return <XCircle className="w-3.5 h-3.5 text-danger-foreground shrink-0" />;
}

function SectionCard({ title, icon: Icon, to, badge, children }: {
  title: string;
  icon: React.ElementType;
  to?: string;
  badge?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-4 py-3 border-b border-border flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon className="w-4 h-4 text-muted-foreground" />
          <h3 className="font-display text-sm text-foreground">{title}</h3>
          {badge && (
            <span className="text-[11px] px-1.5 py-0.5 rounded-full bg-primary/10 text-primary">
              {badge}
            </span>
          )}
        </div>
        {to && (
          <Link to={to} className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors">
            View all <ArrowRight className="w-3 h-3" />
          </Link>
        )}
      </div>
      <div className="p-4">{children}</div>
    </div>
  );
}

const SETTINGS_LABELS: Record<string, string> = {
  email: "Configured SMTP",
  database: "Updated database settings",
};

function actionLabel(action: string, details?: Record<string, unknown> | null): string {
  if (action === "settings_update" && details?.setting) {
    return SETTINGS_LABELS[details.setting as string] || `Updated ${details.setting} settings`;
  }
  const email = details?.email as string | undefined;
  if (action === "user_register") return `User registered${email ? ` · ${email}` : ""}`;
  if (action === "user_invite") return `Invited user${email ? ` · ${email}` : ""}`;
  if (action === "user_deactivate") return `Deactivated user${email ? ` · ${email}` : ""}`;
  if (action === "user_reactivate") return `Reactivated user${email ? ` · ${email}` : ""}`;
  const labels: Record<string, string> = {
    "plugin_install": "Installed plugin",
    "plugin_uninstall": "Uninstalled plugin",
    "plugin_sync": "Synced plugin",
    "share_create": "Created share",
    "share_revoke": "Revoked share",
    "share_access": "Share accessed",
    "alert_create": "Created alert",
    "alert_toggle": "Toggled alert",
    "settings_update": "Updated settings",
    "annotation_create": "Created annotation",
    "fusion_create": "Created fusion",
    "api_key_create": "Created API key",
    "api_key_revoke": "Revoked API key",
  };
  return labels[action] || formatStatus(action.replace(/_/g, " "));
}

// ── Proposed Home: what do I need today? ─────────────────────────────

interface UserDashboardSummary {
  slug: string;
  name: string;
  widget_count?: number;
}

const SECTION_ICONS: Record<AppPage["section"], React.ElementType> = {
  Dashboards: LayoutDashboard,
  Plugins: Store,
  Data: Database,
  System: Settings,
  Help: BookOpen,
};

interface Shortcut extends DescribedPage {
  icon: React.ElementType;
}

function withIcon(d: DescribedPage): Shortcut {
  if (d.kind === "plugin") return { ...d, icon: resolveIcon(d.pluginIcon, Plug) };
  if (d.kind === "dashboard") return { ...d, icon: LayoutDashboard };
  const page = APP_PAGES.find((p) => p.path === d.path);
  return { ...d, icon: page ? SECTION_ICONS[page.section] : ArrowRight };
}

function ShortcutCard({ s, className }: { s: Shortcut; className?: string }) {
  const Icon = s.icon;
  return (
    <Link
      to={s.path}
      className={cn("group flex items-center gap-3 rounded-lg border border-border bg-card p-3 hover:border-primary/40 hover:bg-secondary/30 transition-colors", className)}
    >
      <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-secondary text-muted-foreground group-hover:text-foreground transition-colors">
        <Icon className="h-4 w-4" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm text-foreground">{s.title}</span>
        {s.subtitle && <span className="block truncate text-xs text-muted-foreground">{s.subtitle}</span>}
      </span>
      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
    </Link>
  );
}

interface AttentionRow {
  key: string;
  icon: React.ElementType;
  tone: "warning" | "info";
  title: string;
  detail?: string;
  to: string;
  linkLabel: string;
}

export default function DashboardPage() {
  const [liveHealth, setLiveHealth] = useState<HealthData | null>(null);
  const [configData, setConfigData] = useState<ConfigData | null>(null);
  const [launchpad, setLaunchpad] = useState<LaunchpadData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [showActivity, setShowActivity] = useState(false);

  const { effective: currentUser, hasPermission } = useCurrentUser();
  // Follows the short/full numbers switch (sidebar footer, Settings).
  const { compact: compactNumbers } = useCompactNumbers();
  const isAdmin = hasPermission("system.audit");
  const canSeeJobs = hasPermission("jobs.read");
  const { data: pluginsData } = useApiQuery<{ plugins?: HomePlugin[] }>(["plugins", "list"], "/api/plugins", { staleTime: 60_000 });
  // Same cache entry as the Dashboards page (DASHBOARDS_LIST_QUERY_KEY), so a
  // dashboard created or deleted there shows here at once.
  const { data: dashboardsData, isLoading: dashboardsLoading, isError: dashboardsFailed, refetch: refetchDashboards } = useApiQuery<{ dashboards?: UserDashboardSummary[] }>(["dashboards", "list"], "/api/dashboards/", { staleTime: 60_000 });
  const plugins = pluginsData?.plugins ?? [];
  const dashboards = dashboardsData?.dashboards ?? [];

  const { markBootPageReady } = useBootCoordinator();
  const markedRef = useRef(false);

  const load = useCallback(() => {
    setRefreshing(true);
    Promise.allSettled([
      fetch("/api/health", { cache: "no-store" }).then(r => r.ok ? r.json() : null),
      fetch("/api/health/config", { cache: "no-store" }).then(r => r.ok ? r.json() : null),
      apiFetch("/api/launchpad").then(r => r.ok ? r.json() : null),
    ]).then(([hRes, cRes, lpRes]) => {
      if (hRes.status === "fulfilled") setLiveHealth(hRes.value);
      if (cRes.status === "fulfilled") setConfigData(cRes.value);
      if (lpRes.status === "fulfilled" && lpRes.value) setLaunchpad(lpRes.value);
      setLoading(false);
      setRefreshing(false);
      // B225: signal "first page ready" once initial fetch resolves so the
      // boot splash dismisses to reveal real content. Idempotent.
      if (!markedRef.current) {
        markedRef.current = true;
        markBootPageReady();
      }
    });
  }, [markBootPageReady]);

  useEffect(() => { load(); }, [load]);
  // Auto-refresh every 60s
  useEffect(() => {
    const id = setInterval(load, 60_000);
    return () => clearInterval(id);
  }, [load]);

  const checks = evaluateChecks(liveHealth, configData);
  const { level } = summarize(checks);
  const counts = countByStatus(checks);

  if (loading && !liveHealth) {
    // Skeleton in the shape of the page so it doesn't jump when data arrives.
    return (
      <div className="max-w-[1200px] space-y-6">
        <div className="flex items-center justify-between">
          <Skeleton className="h-4 w-48" />
          <Skeleton className="h-9 w-24 rounded-md" />
        </div>
        <Skeleton className="h-28 rounded-lg" />
        <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
          {[...Array(6)].map((_, i) => <Skeleton key={i} className="h-[62px] rounded-lg" />)}
        </div>
        <div className="grid gap-4 grid-cols-1 lg:grid-cols-2">
          <Skeleton className="h-64 rounded-lg" />
          <Skeleton className="h-64 rounded-lg" />
        </div>
      </div>
    );
  }

  const lp = launchpad || {
    recent_activity: [],
    recent_data_changes: [],
    alerts_summary: { total: 0, enabled: 0, triggered_24h: 0, recent_triggers: [] },
    health_snapshot: null,
    needs_attention: [],
    stats: {},
  };

  const pluginName = (id?: string) =>
    plugins.find((p) => p.id === id)?.display_name
    || lp.recent_data_changes.find((d) => d.plugin_id === id)?.display_name
    || id || "A plugin";

  // ── Needs attention: stale syncs, alerts that fired, links about to expire.
  const attention: AttentionRow[] = [
    ...lp.alerts_summary.recent_triggers.map((t, i) => ({
      key: `alert-${i}`, icon: Bell, tone: "warning" as const,
      title: `Alert fired: ${t.alert_name}`,
      detail: formatRelativeTime(t.triggered_at),
      to: "/alerts", linkLabel: "Alerts",
    })),
    ...lp.needs_attention.map((item, i) => item.type === "overdue_sync"
      ? {
          key: `sync-${i}`, icon: AlertTriangle, tone: "warning" as const,
          title: `${pluginName(item.plugin_id)} is out of date`,
          detail: item.last_sync ? `Last synced ${formatRelativeTime(item.last_sync)}` : undefined,
          // Viewers can't open Jobs; the plugin page shows them its data and last sync.
          to: canSeeJobs ? "/system/jobs" : `/plugin/${item.plugin_id}`,
          linkLabel: canSeeJobs ? "Sync jobs" : "Open plugin",
        }
      : {
          key: `item-${i}`, icon: item.type === "share_expiring" ? Link2 : Clock, tone: "info" as const,
          title: item.message,
          detail: item.expires_at ? `Expires ${formatRelativeTime(item.expires_at)}` : undefined,
          to: item.type === "share_expiring" ? "/shares" : "/system/health",
          linkLabel: item.type === "share_expiring" ? "Shared links" : "Details",
        }),
  ];

  // ── Jump back in: recently visited pages, or the plugins' first pages the first time.
  const pluginIds = pluginsData?.plugins?.map((p) => p.id);
  const dashboardSlugs = dashboardsData?.dashboards?.map((d) => d.slug);
  const recent = readRecentPages(currentUser?.id)
    .filter((p) => stillThere(p.path, pluginIds, dashboardSlugs))
    .slice(0, 6)
    .map((p) => withIcon(describePage(p.path, p.title, plugins, APP_PAGES)));
  const starters = plugins
    .filter((p) => (p.dashboards?.length ?? 0) > 0)
    .slice(0, 6)
    .map((p) => withIcon(describePage(`/plugin/${p.id}/${p.dashboards![0].name}`, p.display_name || p.id, plugins, APP_PAGES)));
  const shortcuts = recent.length > 0 ? recent : starters;

  const problems = checks.filter((c) => c.status !== "pass");

  return (
    <div className="max-w-[1200px] space-y-6">
      <PageHeader
        description={greeting(currentUser?.name)}
        actions={
          <button
            onClick={() => { load(); refetchDashboards(); }}
            disabled={refreshing}
            className={buttonVariants({ variant: "secondary", size: "md" })}
          >
            <RefreshCw className={cn("w-3.5 h-3.5", refreshing && "animate-spin")} />
            Refresh
          </button>
        }
      />

      {/* ── 1. Needs attention: one list, only what needs a person ── */}
      {attention.length > 0 ? (
        <section aria-labelledby="home-attention" className="rounded-lg border border-warning/25 bg-warning/5">
          <h2 id="home-attention" className="px-4 pt-3 pb-1 text-xs font-semibold uppercase tracking-widest text-warning-foreground flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" />
            Needs attention · {attention.length}
          </h2>
          <ul className="divide-y divide-warning/15">
            {attention.map((a) => {
              const Icon = a.icon;
              return (
                <li key={a.key} className="flex items-center gap-3 px-4 py-2.5">
                  <Icon className={cn("w-4 h-4 shrink-0", a.tone === "warning" ? "text-warning-foreground" : "text-info-foreground")} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm text-foreground">{a.title}</span>
                    {a.detail && <span className="block text-xs text-muted-foreground">{a.detail}</span>}
                  </span>
                  <Link to={a.to} className="shrink-0 text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors">
                    {a.linkLabel} <ArrowRight className="w-3 h-3" />
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ) : (
        <div className="flex items-center gap-2 rounded-lg border border-success/25 bg-success/5 px-4 py-3 text-sm text-foreground">
          <CheckCircle2 className="w-4 h-4 shrink-0 text-success-foreground" />
          All caught up: every plugin synced in the last 8 hours and no alerts fired today.
        </div>
      )}

      {/* ── 2. Jump back in ──────────────────────────────────────── */}
      {shortcuts.length > 0 && (
        <section aria-labelledby="home-recent" className="space-y-3">
          <h2 id="home-recent" className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
            {recent.length > 0 ? "Jump back in" : "Start here"}
          </h2>
          <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
            {/* Four on a phone, six from tablet width up. */}
            {shortcuts.map((s, i) => <ShortcutCard key={s.path} s={s} className={i >= 4 ? "hidden sm:flex" : undefined} />)}
          </div>
        </section>
      )}

      {/* ── 3. Your data + alerts and dashboards ─────────────────── */}
      <div className="grid gap-4 grid-cols-1 lg:grid-cols-2 items-start">
        <SectionCard title="Your data" icon={Database} to="/datasets">
          {lp.recent_data_changes.length > 0 ? (
            <ul className="space-y-1">
              {lp.recent_data_changes.map((d) => {
                const plugin = plugins.find((p) => p.id === d.plugin_id);
                const Icon = resolveIcon(plugin?.icon, Plug);
                const stale = isStale(d.last_sync);
                return (
                  <li key={d.plugin_id}>
                    <Link to={`/plugin/${d.plugin_id}`} className="flex items-center gap-3 rounded-md px-2 py-2 hover:bg-secondary/40 transition-colors">
                      <Icon className="w-4 h-4 shrink-0 text-muted-foreground" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm text-foreground">{d.display_name || d.plugin_id}</span>
                        <span className="block text-xs text-muted-foreground tabular-nums">
                          {fmtNumber(d.total_rows ?? 0, compactNumbers)} rows · {d.tables ?? 0} tables
                        </span>
                      </span>
                      {d.last_sync && (
                        <span className="flex items-center gap-1.5 text-xs text-muted-foreground tabular-nums shrink-0" title={formatAbsoluteTime(d.last_sync)}>
                          <span className={cn("h-1.5 w-1.5 rounded-full", stale ? "bg-warning" : "bg-success")} />
                          {formatRelativeTime(d.last_sync)}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState
              compact
              icon={<Plug />}
              title="No syncs yet"
              description="Each installed plugin shows up here after its first sync."
              action={<Link to="/plugins" className={buttonVariants({ variant: "secondary", size: "sm" })}>Installed plugins</Link>}
            />
          )}
        </SectionCard>

        <div className="space-y-4">
          <SectionCard title="Dashboards" icon={LayoutDashboard} to="/dashboards">
            {dashboardsLoading ? (
              <div className="space-y-2">
                {[...Array(3)].map((_, i) => <Skeleton key={i} className="h-7 rounded-md" />)}
              </div>
            ) : dashboardsFailed ? (
              <p className="text-sm text-muted-foreground">Couldn't load your dashboards. Refresh to try again.</p>
            ) : dashboards.length > 0 ? (
              <ul className="space-y-1">
                {dashboards.slice(0, 5).map((d) => (
                  <li key={d.slug}>
                    <Link to={`/dashboards/${d.slug}`} className="flex items-center gap-3 rounded-md px-2 py-1.5 hover:bg-secondary/40 transition-colors">
                      <LayoutDashboard className="w-4 h-4 shrink-0 text-muted-foreground" />
                      <span className="flex-1 truncate text-sm text-foreground">{d.name}</span>
                      {d.widget_count !== undefined && (
                        <span className="text-xs text-muted-foreground tabular-nums">{d.widget_count} widget{d.widget_count !== 1 ? "s" : ""}</span>
                      )}
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                compact
                icon={<LayoutDashboard />}
                title="No dashboards yet"
                description="Put the numbers you check every day on one page."
                action={hasPermission("dashboards.write") ? (
                  <Link to="/dashboards/new" className={buttonVariants({ variant: "secondary", size: "sm" })}>
                    <Plus className="w-3.5 h-3.5" /> Create dashboard
                  </Link>
                ) : undefined}
              />
            )}
          </SectionCard>

          <SectionCard title="Alerts" icon={Bell} to="/alerts"
            badge={lp.alerts_summary.enabled > 0 ? `${lp.alerts_summary.enabled} on` : undefined}
          >
            {lp.alerts_summary.total > 0 ? (
              <p className="text-sm text-muted-foreground">
                {lp.alerts_summary.triggered_24h > 0
                  ? `${lp.alerts_summary.triggered_24h} fired in the last 24 hours (listed above).`
                  : `${lp.alerts_summary.enabled} of ${lp.alerts_summary.total} watching. None fired in the last 24 hours.`}
              </p>
            ) : (
              <div className="flex items-center justify-between gap-3">
                <p className="text-sm text-muted-foreground">No alerts yet. Get told when a number drops, spikes or hits zero.</p>
                <Link to="/alerts?new=1" className={cn(buttonVariants({ variant: "secondary", size: "sm" }), "shrink-0")}>Set up an alert</Link>
              </div>
            )}
          </SectionCard>
        </div>
      </div>

      {/* ── 4. For admins: the instance, in one line ─────────────── */}
      {isAdmin && (
        <section aria-labelledby="home-instance" className="rounded-lg border border-border bg-card">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
            <h2 id="home-instance" className="flex items-center gap-2 text-sm font-display text-foreground">
              <Shield className="w-4 h-4 text-muted-foreground" />
              Instance
            </h2>
            <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <StatusIcon status={level === "healthy" ? "pass" : level === "warning" ? "warn" : "fail"} />
              {labelForLevel(level)} · {counts.pass} passing
              {problems.length > 0 && <> · {problems.map((c) => `${c.label}: ${c.detail}`).join(" · ")}</>}
            </span>
            <span className="flex-1" />
            {lp.recent_activity.length > 0 && (
              <button
                onClick={() => setShowActivity((v) => !v)}
                aria-expanded={showActivity}
                className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors"
              >
                Recent activity ({lp.recent_activity.length})
                <ChevronDown className={cn("w-3 h-3 transition-transform", showActivity && "rotate-180")} />
              </button>
            )}
            <Link to="/system/health" className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors">
              System health <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {showActivity && (
            <ul className="border-t border-border px-4 py-2 space-y-0.5 max-h-64 overflow-y-auto">
              {lp.recent_activity.map((e, i) => (
                <li key={i} className="flex items-center gap-2 py-1.5 text-xs">
                  <Activity className="w-3 h-3 text-muted-foreground shrink-0" />
                  <span className="text-foreground flex-1 truncate">
                    {actionLabel(e.action, e.details)}
                    {e.plugin_id && <span className="text-muted-foreground"> · {pluginName(e.plugin_id)}</span>}
                    {e.user_name && <span className="text-muted-foreground"> · {e.user_name}</span>}
                  </span>
                  <span className="text-muted-foreground tabular-nums shrink-0" title={formatAbsoluteTime(e.created_at)}>
                    {formatRelativeTime(e.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
