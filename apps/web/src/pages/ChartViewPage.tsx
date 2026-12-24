import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { apiFetch } from "@/lib/api";
import DashboardRenderer, { type DashboardSpec } from "@/widgets/DashboardRenderer";
import { ArrowLeft, Sparkles } from "lucide-react";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";

/** A chart an AI app showed this person (MCP tool nousviz_show_chart). The
 *  link opens it here, for apps that can't draw charts or can't reach this
 *  server. The SQL runs again as the viewer, with their own permissions. */
interface AiChart {
  id: string;
  title: string;
  type: string;
  sql: string;
  connection_id?: string;
  db_engine?: string;
  x?: string;
  y?: string[];
  format?: string;
  client_name?: string;
  created_at?: string;
}

export default function ChartViewPage() {
  useMarkBootReadyOnMount();
  const { id } = useParams();
  const [chart, setChart] = useState<AiChart | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    apiFetch(`/api/ai/charts/${encodeURIComponent(id)}`)
      .then(async (r) => {
        if (!r.ok) {
          const body = await r.json().catch(() => ({}));
          throw new Error(typeof body.detail === "string" ? body.detail : "No such chart.");
        }
        return r.json();
      })
      .then(setChart)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="max-w-[1100px] space-y-4">
        <div className="h-8 w-56 bg-secondary rounded animate-pulse" />
        <div className="h-72 bg-card rounded-lg border border-border animate-pulse" />
      </div>
    );
  }

  if (error || !chart) {
    return (
      <div className="text-center py-20">
        <h2 className="font-display text-xl text-foreground mb-2">Chart not found</h2>
        <p className="text-sm text-muted-foreground mb-4">{error || "No chart at this link."}</p>
        <Link to="/dashboards" className="text-sm text-primary hover:text-primary/80">
          Back to Dashboards
        </Link>
      </div>
    );
  }

  const config: Record<string, unknown> = { label: chart.title, title: chart.title, custom_sql: chart.sql };
  if (chart.connection_id && chart.db_engine) {
    config.connection_id = chart.connection_id;
    config.db_engine = chart.db_engine;
  }
  if (chart.x) config.x = chart.x;
  if (chart.y) config.y = chart.y;
  if (chart.format) config.format = chart.format;
  const spec: DashboardSpec = {
    name: `ai-chart-${chart.id}`,
    label: chart.title,
    description: "",
    widgets: [{ type: chart.type, config, position: { row: 0, col: 0, width: chart.type === "kpi" ? 1 : 4 } }],
    panels: [],
    filters: [],
  };
  const when = chart.created_at ? new Date(chart.created_at).toLocaleString() : null;

  return (
    <div className="max-w-[1100px]">
      <div className="flex items-center gap-3 mb-6">
        <Link
          to="/dashboards"
          className="p-1.5 rounded hover:bg-secondary text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
        </Link>
        <div>
          <h1 className="font-display text-lg text-foreground">{chart.title}</h1>
          <p className="text-xs text-muted-foreground mt-0.5 flex items-center gap-1.5">
            <Sparkles className="w-3 h-3" />
            Shown by {chart.client_name || "an AI app"}{when ? ` · ${when}` : ""} · with your current data and permissions
          </p>
        </div>
      </div>

      <DashboardRenderer pluginId="" dashboardName="" preloadedSpec={spec} />

      <details className="mt-6 text-xs text-muted-foreground">
        <summary className="cursor-pointer select-none">SQL</summary>
        <pre className="mt-2 p-3 rounded-md bg-secondary text-foreground overflow-x-auto whitespace-pre-wrap">{chart.sql}</pre>
      </details>
    </div>
  );
}
