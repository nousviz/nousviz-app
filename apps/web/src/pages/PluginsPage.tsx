import { apiFetch } from "@/lib/api";
import { useState, useCallback, useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useApiQuery } from "@/hooks/useApiQuery";
import { Link } from "react-router-dom";
import {
  RefreshCw,
  Store,
  Trash2,
  ExternalLink,
  ArrowUp,
  CheckCircle2,
  ShieldCheck,
  ShieldAlert,
  Settings2,
  GitBranch,
} from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Skeleton } from "@/components/ui/Skeleton";
import PluginAvatar from "@/components/plugins/PluginAvatar";
import UninstallPluginModal from "@/components/plugins/UninstallPluginModal";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";
import { useConfirm } from "@/components/ui/ConfirmProvider";

interface UpdateStatus {
  source_class: string;
  installed_version: string | null;
  latest_version: string | null;
  update_available: boolean;
  last_error: string | null;
}

interface FrontendStatus {
  components: { name: string; path: string }[];
  trusted: boolean;
  needs_consent: boolean;
  // B304 (v0.10.0.5): plugin opts into the path-scoped admin-session cookie auth path.
  admin_proxy?: boolean;
}

interface Plugin {
  id: string;
  display_name: string;
  version: string;
  icon?: string;
  description?: string;
  publisher?: { name: string; verified?: boolean; website?: string };
  category?: string;
  type?: string;
  dashboards?: { name: string; label: string }[];
  update_status?: UpdateStatus;
  frontend?: FrontendStatus;
}

// v0.10.0.7 (Phase 14 / P14.1): data fetch moved to TanStack Query.
// Repeat navigation to /plugins now reads from the shared query cache
// instead of re-fetching. Sidebar prefetch on hover (see Sidebar.tsx)
// warms the cache so the click feels instant.

// Shape of /api/plugins — either a bare array (legacy) or {plugins: [...]}.
type PluginsResponse = Plugin[] | { plugins: Plugin[] };

// Cache key — used by useApiQuery and by the sidebar hover-prefetch.
export const PLUGINS_QUERY_KEY = ["plugins", "list"] as const;

export default function PluginsPage() {
  const confirm = useConfirm();
  useMarkBootReadyOnMount();
  const queryClient = useQueryClient();

  // Mutation-side state (these are operator-visible action states, not data).
  const [uninstallTarget, setUninstallTarget] = useState<{ id: string; name: string } | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [updateMessage, setUpdateMessage] = useState<string | null>(null);

  // Data fetch via the shared query cache.
  // Retry budget mirrors the pre-v0.10.0.7 logic: 5 attempts × ~1.5s spacing
  // covers the typical PM2 reload window during plugin install/uninstall.
  // Pre-existing cached data stays on screen if a refetch fails (TanStack
  // default — no manual "preserve on error" handling needed).
  const { data, isLoading, error } = useApiQuery<PluginsResponse>(
    PLUGINS_QUERY_KEY,
    "/api/plugins",
    {
      retry: 4,                                  // 5 attempts total
      retryDelay: () => 1500,                    // fixed 1.5s — matches old behaviour
    },
  );

  const plugins: Plugin[] = useMemo(
    () => (Array.isArray(data) ? data : data?.plugins ?? []),
    [data],
  );

  const loadError = error
    ? "Failed to load plugins. Reload the page to retry."
    : null;

  // Trigger a background refresh after mutations. The cache shows
  // stale-while-revalidate — UI doesn't flash a loading state, but
  // new data appears once the refetch lands.
  const refreshPlugins = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: PLUGINS_QUERY_KEY });
  }, [queryClient]);

  const handleTrustFrontend = async (pluginId: string) => {
    try {
      const res = await apiFetch(`/api/plugins/${pluginId}/trust-frontend`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setUpdateMessage(`Trust failed for ${pluginId}: ${body?.detail || res.status}`);
      } else {
        setUpdateMessage(`Trusted ${pluginId} frontend code. Hard-refresh to load components.`);
        refreshPlugins();
      }
    } catch (e: unknown) {
      setUpdateMessage(`Trust failed for ${pluginId}: ${e instanceof Error ? e.message : "request failed"}`);
    }
  };

  const handleRevokeFrontend = async (pluginId: string) => {
    if (!(await confirm({
      title: `Revoke code trust for ${pluginId}?`,
      message: "Custom widgets from this plugin stop loading on the next page load.",
      confirmLabel: "Revoke trust",
    }))) {
      return;
    }
    try {
      const res = await apiFetch(`/api/plugins/${pluginId}/revoke-frontend-trust`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setUpdateMessage(`Revoke failed for ${pluginId}: ${body?.detail || res.status}`);
      } else {
        setUpdateMessage(`Revoked ${pluginId} frontend trust.`);
        refreshPlugins();
      }
    } catch (e: unknown) {
      setUpdateMessage(`Revoke failed for ${pluginId}: ${e instanceof Error ? e.message : "request failed"}`);
    }
  };

  const handleCheckUpdate = async (pluginId: string, displayName: string) => {
    setUpdateMessage(`Checking ${displayName} for updates...`);
    try {
      const res = await apiFetch(`/api/plugins/${pluginId}/check-update`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        setUpdateMessage(`Check failed for ${displayName}: ${data?.detail || res.status}`);
        return;
      }
      if (data.update_available) {
        setUpdateMessage(
          `${displayName}: update available (v${data.installed_version} → v${data.latest_version})`,
        );
      } else if (data.last_error) {
        setUpdateMessage(`${displayName}: ${data.last_error}`);
      } else {
        setUpdateMessage(`${displayName} is up to date (v${data.installed_version})`);
      }
      refreshPlugins();
    } catch (e: unknown) {
      setUpdateMessage(`Check failed for ${displayName}: ${e instanceof Error ? e.message : "request failed"}`);
    }
  };

  const handleUpdate = async (pluginId: string, displayName: string) => {
    if (updatingId) return;
    setUpdatingId(pluginId);
    setUpdateMessage(null);
    try {
      const res = await apiFetch(`/api/plugins/${pluginId}/update`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        setUpdateMessage(`Update failed for ${displayName}: ${data?.detail || "unknown error"}`);
      } else {
        setUpdateMessage(
          `Updated ${displayName}: v${data.from_version || "?"} → v${data.to_version || "?"}`
        );
        refreshPlugins();
      }
    } catch (e: unknown) {
      setUpdateMessage(`Update failed for ${displayName}: ${e instanceof Error ? e.message : "request failed"}`);
    } finally {
      setUpdatingId(null);
    }
  };

  // No useEffect needed for initial load — useApiQuery fetches on mount.

  const updatesAvailable = plugins.filter((p) => p.update_status?.update_available).length;

  return (
    <div className="max-w-[1400px] space-y-6">
      <PageHeader
        description={
          plugins.length > 0
            ? `${plugins.length} installed${updatesAvailable ? ` · ${updatesAvailable} update${updatesAvailable === 1 ? "" : "s"} available` : ""}. Update, configure or remove them here.`
            : "Plugins you install appear here."
        }
        actions={
          <>
            <Link to="/install-plugin" className={buttonVariants({ variant: "secondary" })}>
              <GitBranch /> Install from Git
            </Link>
            <Link to="/marketplace" className={buttonVariants({ variant: "primary" })}>
              <Store /> Browse Marketplace
            </Link>
          </>
        }
      />

      {isLoading && plugins.length === 0 && (
        <Card className="divide-y divide-border">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="flex items-center gap-4 px-5 py-4">
              <Skeleton className="h-10 w-10 rounded-lg" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-3.5 w-48" />
                <Skeleton className="h-3 w-3/4" />
              </div>
              <Skeleton className="h-8 w-24 rounded-md hidden sm:block" />
            </div>
          ))}
        </Card>
      )}
      {loadError && <p className="text-sm text-danger-foreground">{loadError}</p>}
      {updateMessage && (
        <div className="rounded-lg border border-info/25 bg-info/10 px-4 py-2.5 text-sm text-info-foreground flex items-center justify-between gap-3">
          <span>{updateMessage}</span>
          <Button variant="ghost" size="sm" onClick={() => setUpdateMessage(null)}>
            Dismiss
          </Button>
        </div>
      )}

      {!isLoading && !loadError && plugins.length === 0 && (
        <EmptyState
          icon={<Store />}
          title="No plugins installed yet"
          description="Plugins connect NousViz to your data sources and add dashboards. Find one in the Marketplace."
          action={
            <Link to="/marketplace" className={buttonVariants({ variant: "primary" })}>
              <Store /> Browse Marketplace
            </Link>
          }
        />
      )}

      {!isLoading && !loadError && plugins.length > 0 && (
        <Card className="divide-y divide-border overflow-hidden">
          {plugins.map((plugin) => {
            const name = plugin.display_name || plugin.id;
            const hasFrontend = !!plugin.frontend && plugin.frontend.components.length > 0;
            const componentNames = plugin.frontend?.components.map((c) => c.name).join(", ");
            return (
              <div
                key={plugin.id}
                className="px-4 py-4 sm:px-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-4 transition-colors hover:bg-secondary/30"
              >
                {/* On phones the avatar is dropped and the actions get their own row,
                    so the name and details keep the full width. */}
                <PluginAvatar icon={plugin.icon} className="hidden sm:inline-flex" />

                <div className="flex-1 min-w-0 space-y-1">
                  <div className="flex items-center gap-x-2 gap-y-1 flex-wrap">
                    <h3 className="font-display text-sm text-foreground">{name}</h3>
                    <span className="text-xs font-mono-deck text-muted-foreground">v{plugin.version}</span>
                    {plugin.publisher?.name && (
                      <span className="text-xs text-muted-foreground inline-flex items-center gap-1">
                        by {plugin.publisher.name}
                        {plugin.publisher.verified && (
                          <CheckCircle2 className="w-3 h-3 text-info-foreground" aria-label="Verified publisher" />
                        )}
                      </span>
                    )}
                    {plugin.type === "utility" && <Badge>Utility</Badge>}
                    {plugin.update_status?.update_available && (
                      <Badge tone="info" title={`Latest: v${plugin.update_status.latest_version}`}>
                        <ArrowUp /> v{plugin.update_status.latest_version} available
                      </Badge>
                    )}
                    {/* B151 (v0.9.4): frontend trust state. Trusted is the normal case,
                        so it gets a quiet mark; only "needs trust" stands out. */}
                    {hasFrontend &&
                      (plugin.frontend!.trusted ? (
                        <Badge title={`Custom interface, trusted: ${componentNames}`}>
                          <ShieldCheck /> Custom UI
                        </Badge>
                      ) : (
                        <Badge tone="warning" title={`Custom interface waiting for trust: ${componentNames}`}>
                          <ShieldAlert /> Needs trust
                        </Badge>
                      ))}
                  </div>
                  {plugin.description && (
                    <p className="text-xs text-muted-foreground line-clamp-1">{plugin.description}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5 sm:flex-nowrap sm:shrink-0">
                  {hasFrontend && !plugin.frontend!.trusted && (
                    <Button
                      size="sm"
                      onClick={() => handleTrustFrontend(plugin.id)}
                      title="This plugin includes its own interface code. Trust it to load that code."
                    >
                      <ShieldCheck /> Trust
                    </Button>
                  )}
                  {hasFrontend && plugin.frontend!.trusted && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleRevokeFrontend(plugin.id)}
                      title="Stop loading this plugin's own interface code"
                    >
                      Revoke trust
                    </Button>
                  )}
                  {plugin.update_status?.update_available && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => handleUpdate(plugin.id, name)}
                      disabled={updatingId === plugin.id}
                      title={`Update from v${plugin.update_status.installed_version} to v${plugin.update_status.latest_version}`}
                    >
                      <ArrowUp /> {updatingId === plugin.id ? "Updating…" : "Update"}
                    </Button>
                  )}
                  <Link
                    to={plugin.type === "utility" ? `/plugin/${plugin.id}/settings` : `/plugins/${plugin.id}`}
                    className={buttonVariants({ variant: "secondary", size: "sm" })}
                  >
                    {plugin.type === "utility" ? <Settings2 /> : <ExternalLink />}
                    {plugin.type === "utility" ? "Configure" : "Details"}
                  </Link>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => handleCheckUpdate(plugin.id, name)}
                    title="Check for updates"
                    aria-label={`Check ${name} for updates`}
                  >
                    <RefreshCw />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setUninstallTarget({ id: plugin.id, name })}
                    title={`Uninstall ${name}`}
                    aria-label={`Uninstall ${name}`}
                    className="hover:text-danger-foreground hover:bg-danger/10"
                  >
                    <Trash2 />
                  </Button>
                </div>
              </div>
            );
          })}
        </Card>
      )}
      {uninstallTarget && (
        <UninstallPluginModal
          pluginId={uninstallTarget.id}
          pluginName={uninstallTarget.name}
          onClose={() => setUninstallTarget(null)}
          onComplete={() => {
            setUninstallTarget(null);
            refreshPlugins();
            window.dispatchEvent(new CustomEvent("nousviz:plugins-changed"));
          }}
        />
      )}
    </div>
  );
}
