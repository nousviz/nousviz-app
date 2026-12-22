import { useState, useEffect, lazy, Suspense } from "react";
import { refreshDocumentTitle } from "./lib/documentTitle";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { ThemeProvider } from "@/hooks/useTheme";
import { CompactNumbersProvider } from "@/hooks/useCompactNumbers";
import { CurrentUserProvider } from "@/hooks/useCurrentUser";
import { ToastProvider } from "@/components/ui/Toast";
import { ConfirmProvider } from "@/components/ui/ConfirmProvider";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}
import AuthGate from "./components/layout/AuthGate";
// Pages and first-run dialogs load on demand, so the first visit downloads
// only the app frame (sidebar, top bar, sign-in) and the page being opened.
import { SETUP_KEY } from "./lib/setup";
const SetupWizard = lazy(() => import("./components/SetupWizard"));
import AppLayout from "./components/layout/AppLayout";
import EmbedLayout from "./components/layout/EmbedLayout";
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const MarketplacePage = lazy(() => import("./pages/MarketplacePage"));

const ConnectionsPage = lazy(() => import("./pages/ConnectionsPage"));
const ConnectionDetailPage = lazy(() => import("./pages/ConnectionDetailPage"));
const ConnectionTableRowsPage = lazy(() => import("./pages/ConnectionTableRowsPage"));
const DataPage = lazy(() => import("./pages/DataPage"));
const DatasetsPage = lazy(() => import("./pages/DatasetsPage"));
const DatasetDetailPage = lazy(() => import("./pages/DatasetDetailPage"));
const DataGuidePage = lazy(() => import("./pages/DataGuidePage"));
const SharesPage = lazy(() => import("./pages/SharesPage"));
const AlertsPage = lazy(() => import("./pages/AlertsPage"));
const AnnotationsPage = lazy(() => import("./pages/AnnotationsPage"));
const PluginsPage = lazy(() => import("./pages/PluginsPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const HealthOverviewPage = lazy(() => import("./pages/HealthOverviewPage"));
const PluginPage = lazy(() => import("./pages/PluginPage"));
const EmbedDashboardPage = lazy(() => import("./pages/EmbedDashboardPage"));
const EmbedWidgetPage = lazy(() => import("./pages/EmbedWidgetPage"));
const EmbedPluginPage = lazy(() => import("./pages/EmbedPluginPage"));
const EmbedMultiPage = lazy(() => import("./pages/EmbedMultiPage"));
import CanvasLayout from "./components/layout/CanvasLayout";
const CanvasPage = lazy(() => import("./pages/CanvasPage"));
const BuildAPluginPage = lazy(() => import("./pages/BuildAPluginPage"));
const PluginDetailPage = lazy(() => import("./pages/PluginDetailPage"));
const DocsPage = lazy(() => import("./pages/DocsPage"));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage"));
const SharedViewPage = lazy(() => import("./pages/SharedViewPage"));
const AcceptInvitePage = lazy(() => import("./pages/AcceptInvitePage"));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage"));
const AdminCliPage = lazy(() => import("./pages/AdminCliPage"));
const ApiReferencePage = lazy(() => import("./pages/ApiReferencePage"));
const SystemPermissionsPage = lazy(() => import("./pages/SystemPermissionsPage"));
const SystemUsersPage = lazy(() => import("./pages/SystemUsersPage"));
const InstallPluginPage = lazy(() => import("./pages/InstallPluginPage"));
const DashboardManagerPage = lazy(() => import("./pages/DashboardManagerPage"));
const DashboardViewPage = lazy(() => import("./pages/DashboardViewPage"));
const DashboardBuilderPage = lazy(() => import("./pages/DashboardBuilderPage"));

refreshDocumentTitle();

export default function App() {
  const [showWizard, setShowWizard] = useState(false);

  useEffect(() => {
    // Only show wizard if localStorage hasn't recorded completion
    if (localStorage.getItem(SETUP_KEY)) return;
    // Also skip if the server is already configured (e.g. after localStorage clear)
    fetch("/api/health/config", { cache: "no-store" })
      .then(r => r.json())
      .then((d: { superadmin_exists?: boolean }) => {
        if (d.superadmin_exists) {
          localStorage.setItem(SETUP_KEY, "true");
        } else {
          setShowWizard(true);
        }
      })
      .catch(() => {
        // API unreachable — show wizard so operator can diagnose
        setShowWizard(true);
      });
  }, []);

  return (
    <ThemeProvider>
    <CompactNumbersProvider>
    {/* In-app confirm dialog and notifications, used instead of the
        browser's confirm() and alert() boxes. */}
    <ToastProvider>
    <ConfirmProvider>
    {showWizard && (
      <Suspense fallback={null}>
        <SetupWizard onClose={() => setShowWizard(false)} />
      </Suspense>
    )}
    <AuthGate>
    <CurrentUserProvider>
    <BrowserRouter>
      <ScrollToTop />
      <Suspense fallback={null}>
      <Routes>
        {/* Main app — with sidebar + topbar */}
        <Route element={<AppLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="marketplace" element={<MarketplacePage />} />
          <Route path="build-a-plugin" element={<BuildAPluginPage />} />
          {/* B165 (v0.9.5): Connections promoted to top-level. The
              old /settings/connections URL redirects here for bookmark
              compatibility. ConnectionsPanel.tsx (the duplicate inside
              Settings) was deleted as part of the same release. */}
          {/* v1.0: unified Data Explorer. /data is the one nav entry that
              lists every source (operator connections + plugin sources).
              /connections and /datasets stay live for bookmark compat and
              are still the right home for credential management. */}
          <Route path="data" element={<DataPage />} />
          <Route path="connections" element={<ConnectionsPage />} />
          <Route path="connections/:id" element={<ConnectionDetailPage />} />
          <Route path="connections/:id/tables/:schema/:table" element={<ConnectionTableRowsPage />} />
          <Route path="settings/connections" element={<Navigate to="/connections" replace />} />
          <Route path="datasets" element={<DatasetsPage />} />
          {/* P233 G: the data guide for one plugin — questions, key numbers,
              tables, and the semantic score. Also a tab on the plugin page. */}
          <Route path="datasets/:plugin" element={<DataGuidePage />} />
          {/* B170 (v0.9.5.2): row-browsing for a single (plugin, table)
              moved from a top-level /data-port page to a drilldown leaf. */}
          <Route path="datasets/:plugin/:table" element={<DatasetDetailPage />} />
          <Route path="shares" element={<SharesPage />} />
          <Route path="alerts" element={<AlertsPage />} />
          <Route path="annotations" element={<AnnotationsPage />} />
          <Route path="plugins" element={<PluginsPage />} />
          <Route path="plugins/:pluginId" element={<PluginDetailPage />} />
          <Route path="marketplace/:pluginId" element={<PluginDetailPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="settings/:tab" element={<SettingsPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          {/* P112 v0.8.3: /system/:tab is canonical; /system bare redirects
              to /system/health. /health-overview stays working for existing
              bookmarks. Path params match the rest of the app's convention
              (/settings/:tab etc) — no query strings. */}
          <Route path="health-overview" element={<Navigate to="/system/health" replace />} />
          <Route path="system" element={<Navigate to="/system/health" replace />} />
          {/* B230 (v0.9.8.3): RBAC audit matrix. Specific path before
              /system/:tab so the literal match beats the param match. */}
          <Route path="system/permissions" element={<SystemPermissionsPage />} />
          {/* B252 (v0.9.10.0.2): user management moved from Settings → Users
              to System → Users. Same component (UsersPanel); cleaner home. */}
          <Route path="system/users" element={<SystemUsersPage />} />
          {/* Backward-compat: bookmarks to /settings/users redirect. */}
          <Route path="settings/users" element={<Navigate to="/system/users" replace />} />
          <Route path="system/:tab" element={<HealthOverviewPage />} />
          <Route path="admin/cli" element={<AdminCliPage />} />
          {/* B221 (v0.9.7.1): native API reference page. Path is
              /docs/api — NOT /api/* — because /api/* is reserved for the
              FastAPI backend namespace and gets caught by AuthMiddleware. */}
          <Route path="docs/api" element={<ApiReferencePage />} />
          <Route path="install-plugin" element={<InstallPluginPage />} />
          {/* B170 (v0.9.5.2): /data-port retired. Old bookmarks redirect
              to /datasets. Deep-links with ?plugin=&table= are NOT preserved
              (the new URL shape is /datasets/:plugin/:table). */}
          <Route path="data-port" element={<Navigate to="/datasets" replace />} />
          <Route path="data-port/*" element={<Navigate to="/datasets" replace />} />
          <Route path="plugin/:pluginId/*" element={<PluginPage />} />
          <Route path="dashboards" element={<DashboardManagerPage />} />
          <Route path="dashboards/new" element={<DashboardBuilderPage />} />
          <Route path="dashboards/edit/:slug" element={<DashboardBuilderPage />} />
          <Route path="dashboards/:slug" element={<DashboardViewPage />} />
          <Route path="docs" element={<DocsPage />} />
          <Route path="docs/:slug" element={<DocsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>

        {/* Embed routes — no sidebar/topbar, just the content + badge */}
        <Route element={<EmbedLayout />}>
          <Route path="embed/dashboard/:pluginId/:dashboardName" element={<EmbedDashboardPage />} />
          <Route path="embed/widget/:pluginId/:dashboardName/:widgetIndex" element={<EmbedWidgetPage />} />
          <Route path="embed/page/:pluginId/:pageName" element={<EmbedPluginPage />} />
          <Route path="embed/plugin/:pluginId" element={<EmbedMultiPage />} />
        </Route>
        {/* Canvas routes — full-page takeover, custom theming, no app shell */}
        <Route element={<CanvasLayout />}>
          <Route path="canvas/:pluginId/:pageName" element={<CanvasPage />} />
        </Route>

        {/* Shared view — no app shell, no auth (password checked by the share API) */}
        <Route path="shared/:shareId" element={<SharedViewPage />} />

        {/* Accept invite — no app shell, no auth (token in URL validates the invite) */}
        <Route path="accept-invite" element={<AcceptInvitePage />} />

        {/* B251 (v0.9.10.0.3): password reset link landing page — no app shell, no
            auth (token in URL validates and is consumed by /api/auth/reset-password). */}
        <Route path="reset-password" element={<ResetPasswordPage />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
    </CurrentUserProvider>
    </AuthGate>
    </ConfirmProvider>
    </ToastProvider>
    </CompactNumbersProvider>
    </ThemeProvider>
  );
}
