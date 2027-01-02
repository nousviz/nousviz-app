import { Suspense, useSyncExternalStore, type ReactNode } from "react";
import ErrorBoundary from "@/components/ErrorBoundary";
import {
  subscribePluginComponents,
  getPluginComponentsSnapshot,
  getPluginLoaderCompletedSnapshot,
} from "./plugin-components";

/**
 * Renders a component by its registry name: `type: custom` dashboard widgets,
 * and a plugin's `frontend.settings_component` on its Settings tab.
 * `missing` is shown instead of the error card when it isn't registered.
 */
export default function PluginComponent({ name, pluginId, dashboardName, config, missing }: {
  name: string;
  pluginId: string;
  dashboardName: string;
  config: Record<string, unknown>;
  missing?: ReactNode;
}) {
  // B223 (v0.9.7.6): subscribe to the registry so a late `registerPluginComponent`
  // (race with navigation, runtime-trusted plugin) re-resolves without a manual reload.
  const components = useSyncExternalStore(
    subscribePluginComponents,
    getPluginComponentsSnapshot,
    getPluginComponentsSnapshot,
  );
  // v0.10.0.5.1: also subscribe to the loader-completion flag. While the
  // loader is still walking /api/plugins (which can take 5-10s with 17+
  // installed plugins), show a neutral "Loading widget…" placeholder
  // instead of the alarming "Unknown custom component" error. The error
  // is only correct AFTER the loader has demonstrably finished and the
  // widget still isn't registered.
  const pluginLoaderDone = useSyncExternalStore(
    subscribePluginComponents,
    getPluginLoaderCompletedSnapshot,
    getPluginLoaderCompletedSnapshot,
  );

  const Component = components[name];
  if (!Component) {
    if (!pluginLoaderDone) {
      // Skeleton matches the bare card a custom plugin component
      // typically renders inside: header strip + body block. Cleaner
      // visual handoff than literal "Loading widget…" text.
      return (
        <div className="bg-card rounded-lg border border-border p-4 animate-pulse space-y-3">
          <div className="h-3 w-24 bg-secondary rounded" />
          <div className="h-24 bg-secondary/40 rounded" />
        </div>
      );
    }
    if (missing !== undefined) return <>{missing}</>;
    return (
      <div className="bg-card rounded-lg border border-red-500/30 p-4 text-xs text-danger-foreground">
        Unknown custom component: {name}
      </div>
    );
  }
  // B154 (v0.9.4.6): wrap each custom plugin component in its own
  // ErrorBoundary. Without this, a single broken plugin widget
  // (e.g. one whose bundle externalises React and fails to import)
  // bubbles up to the route-level ErrorBoundary in AppLayout and
  // takes out the whole page — sidebar, tabs, every other panel.
  // The fallback renders an inline card so the rest of the dashboard
  // continues to function.
  return (
    <ErrorBoundary
      context={`plugin-widget:${pluginId}/${name}`}
      fallback={(error, reset) => (
        <div className="bg-card rounded-lg border border-amber-500/30 p-4 text-xs space-y-2">
          <div className="text-warning-foreground font-medium">
            Widget failed to render: {name}
          </div>
          <div className="text-muted-foreground">
            {error.message}
          </div>
          <button
            type="button"
            onClick={reset}
            className="text-[11px] text-primary hover:underline"
          >
            Retry
          </button>
        </div>
      )}
    >
      <Suspense fallback={
        <div className="bg-card rounded-lg border border-border p-4 animate-pulse space-y-3">
          <div className="h-3 w-24 bg-secondary rounded" />
          <div className="h-24 bg-secondary/40 rounded" />
        </div>
      }>
        <Component pluginId={pluginId} dashboardName={dashboardName} config={config} />
      </Suspense>
    </ErrorBoundary>
  );
}
