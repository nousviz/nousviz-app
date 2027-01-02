import { useState, useEffect, useRef, useCallback, lazy, Suspense } from "react";
import { setPageTitle } from "@/lib/documentTitle";
import { recordRecentPage } from "@/lib/recentPages";
import { pageTitle } from "@/lib/navigation";
import { useApiQuery } from "@/hooks/useApiQuery";
import { useLocation, Link, NavLink } from "react-router-dom";
import SidebarLogo from "./SidebarLogo";
import { UserAvatar } from "@/components/ui/UserAvatar";
import { Search, Github, MessageSquare, RefreshCw, Menu, Shield, X, CheckCircle2, AlertTriangle, XCircle, LogOut, User, ExternalLink, HelpCircle, BookOpen, Code, Terminal } from "lucide-react";
// Both dialogs load only when opened, keeping them out of the first download.
const SslSetupModal = lazy(() => import("@/components/SslSetupModal"));
const SetupWizard = lazy(() => import("@/components/SetupWizard"));
import CheckAction from "@/components/health/CheckAction";
import { evaluateChecks, summarize, type HealthData, type ConfigData } from "@/lib/health-checks";
import { useCompactNumbers } from "@/hooks/useCompactNumbers";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { cn } from "@/lib/utils";
import { apiFetch } from "@/lib/api";
import NotesPanel from "@/widgets/NotesPanel";
import ShareButton from "@/widgets/ShareButton";
import CommandPalette from "@/widgets/CommandPalette";
import { buttonVariants } from "@/components/ui/Button";
import { Tooltip } from "@/components/ui/Tooltip";

/** Close a top-bar menu on a click outside it or on Escape. */
function useDismiss(open: boolean, ref: React.RefObject<HTMLElement | null>, close: () => void) {
  useEffect(() => {
    if (!open) return;
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) close();
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open, ref, close]);
}

// The palette opens with Cmd+K on a Mac and Ctrl+K elsewhere; show the right one.
const IS_MAC = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

const API_BASE = "/api";
const TOKEN_KEY = "nousviz_auth_token";


// P215: the warnings the operator last closed the banner on.
const BANNER_DISMISSED_KEY = "nousviz:banner_dismissed_sig";

function HelpLink({ to, icon: Icon, label, hint, active }: { to: string; icon: React.ElementType; label: string; hint: string; active: boolean }) {
  return (
    <Link
      to={to}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-start gap-2.5 px-3 py-2 transition-colors",
        active ? "bg-secondary text-foreground" : "text-muted-foreground hover:text-foreground hover:bg-secondary/50",
      )}
    >
      <Icon className="w-3.5 h-3.5 mt-0.5 shrink-0" />
      <span className="min-w-0">
        <span className="block text-xs text-foreground">{label}</span>
        <span className="block text-[11px] text-muted-foreground">{hint}</span>
      </span>
    </Link>
  );
}

export default function Topbar({ sidebarCollapsed, onMenuClick }: { sidebarCollapsed: boolean; onMenuClick: () => void }) {
  const location = useLocation();
  useCompactNumbers(); // register context — values consumed by child components
  const [notesOpen, setNotesOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  const [noteCount, setNoteCount] = useState(0);
  const [healthData, setHealthData] = useState<HealthData | null>(null);
  const [configData, setConfigData] = useState<ConfigData | null>(null);
  const [healthOpen, setHealthOpen] = useState(false);
  const [healthChecking, setHealthChecking] = useState(false);
  // A manual re-check can finish in a few milliseconds; keep the icon
  // spinning briefly so the click visibly did something.
  const [manualCheck, setManualCheck] = useState(false);
  const healthRef = useRef<HTMLDivElement>(null);
  const [healthWarnings, setHealthWarnings] = useState<{ id: string; label: string; detail: string; onClick?: string; href?: string }[]>([]);
  const [showBanner, setShowBanner] = useState(false);
  const bannerSigRef = useRef("");
  const [showSslModal, setShowSslModal] = useState(false);
  const [showWizard, setShowWizard] = useState(false);
  // B236 (v0.9.10.0): Topbar shows the EFFECTIVE user — when impersonating
  // Alice, the topbar should show Alice's avatar and name, matching the
  // session's effective identity. The actor's identity is surfaced via the
  // ImpersonationBanner mounted in AppLayout.
  const { effective: currentUser, hasPermission } = useCurrentUser();
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);

  // Sync banner visibility to a CSS variable so AppLayout can adjust top padding
  const bannerVisible = showBanner && healthWarnings.length > 0;
  useEffect(() => {
    document.documentElement.style.setProperty("--banner-h", bannerVisible ? "30px" : "0px");
  }, [bannerVisible]);

  const closeHealth = useCallback(() => setHealthOpen(false), []);
  useDismiss(healthOpen, healthRef, closeHealth);
  const path = location.pathname;
  // Same cache entry as the sidebar's plugin list, so this adds no request.
  const { data: pluginsData } = useApiQuery<{ plugins?: { id: string; display_name?: string; name?: string }[] }>(
    ["plugins", "list"],
    "/api/plugins",
    { staleTime: 60_000 },
  );
  const title = pageTitle(path, (id) => {
    const p = pluginsData?.plugins?.find((x) => x.id === id);
    return p?.display_name || p?.name;
  });

  // Browser tab title follows the page (Home keeps the product title).
  useEffect(() => {
    setPageTitle(path === "/" ? undefined : title);
  }, [path, title]);

  // Remember the page for "Recent" in the search palette.
  useEffect(() => {
    recordRecentPage(currentUser?.id, { path, title });
  }, [path, title, currentUser?.id]);

  const openNotes = useCallback(() => setNotesOpen(true), []);

  // Cmd+K to open search
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Health check — polled every 30 seconds, and on demand from the
  // System Status panel's re-check button.
  const checkHealth = useCallback(async () => {
    setHealthChecking(true);
    try {
      const bust = `?_=${Date.now()}`;
      const [healthRes, configRes] = await Promise.all([
        fetch(`${API_BASE}/health${bust}`, { signal: AbortSignal.timeout(5000), cache: "no-store" }),
        fetch(`${API_BASE}/health/config${bust}`, { signal: AbortSignal.timeout(5000), cache: "no-store" }),
      ]);
      let hData: HealthData | null = null;
      let cData: ConfigData | null = null;
      if (healthRes.ok) { hData = await healthRes.json(); setHealthData(hData); }
      if (configRes.ok) { cData = await configRes.json(); setConfigData(cData); }

      // Compute warnings for banner
      const checks = evaluateChecks(hData, cData);
      const warns = checks.filter(c => c.status === "warn" || c.status === "fail");
      setHealthWarnings(warns.map(c => ({ id: c.id, label: c.label, detail: c.detail, onClick: c.action?.onClick, href: c.action?.href })));
      // P215: closing the banner sticks (across tabs and logins) until
      // the set of warnings changes.
      const sig = warns.map(c => `${c.id}:${c.status}:${c.detail}`).sort().join("|");
      bannerSigRef.current = sig;
      let dismissedSig: string | null = null;
      try { dismissedSig = localStorage.getItem(BANNER_DISMISSED_KEY); } catch { /* storage blocked */ }
      setShowBanner(warns.length > 0 && dismissedSig !== sig);
    } catch {
      setHealthData(null);
    } finally {
      setHealthChecking(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
    const interval = setInterval(checkHealth, 30_000);
    return () => clearInterval(interval);
  }, [checkHealth]);

  const recheckHealth = async () => {
    const started = Date.now();
    setManualCheck(true);
    await checkHealth();
    setTimeout(() => setManualCheck(false), Math.max(0, 600 - (Date.now() - started)));
  };

  // B230 (v0.9.8.3): currentUser comes from useCurrentUser() context
  // (provided by CurrentUserProvider in App.tsx). No per-component
  // /api/auth/me fetch — single source of truth.

  const closeUserMenu = useCallback(() => setUserMenuOpen(false), []);
  useDismiss(userMenuOpen, userMenuRef, closeUserMenu);

  // Help menu: docs, API reference, Admin CLI, GitHub (the sidebar's old Resources section).
  const [helpOpen, setHelpOpen] = useState(false);
  const helpRef = useRef<HTMLDivElement>(null);
  const closeHelp = useCallback(() => setHelpOpen(false), []);
  useDismiss(helpOpen, helpRef, closeHelp);
  const onHelpPage = path === "/docs" || path.startsWith("/docs/") || path.startsWith("/admin/cli");

  // Close the menus on navigation
  useEffect(() => { setUserMenuOpen(false); setHelpOpen(false); }, [path]);

  function handleLogout() {
    apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    localStorage.removeItem(TOKEN_KEY);
    // B350: a dismissed "background jobs are not running" banner comes
    // back at the next sign-in while the problem lasts.
    try { sessionStorage.removeItem("nousviz_background_jobs_dismissed"); } catch { /* storage unavailable */ }
    window.location.href = "/";
  }

  // Fetch note count for current page
  useEffect(() => {
    (async () => {
      try {
        const res = await apiFetch(`${API_BASE}/notes?page_path=${encodeURIComponent(path)}`);
        const data = await res.json();
        setNoteCount(data.count);
      } catch {
        setNoteCount(0);
      }
    })();
  }, [path, notesOpen]);

  return (
    <>
      <Suspense fallback={null}>
        {showSslModal && (
          <SslSetupModal
            onClose={() => setShowSslModal(false)}
            onComplete={() => { setShowBanner(false); }}
          />
        )}
        {showWizard && (
          <SetupWizard onClose={() => setShowWizard(false)} />
        )}
      </Suspense>
      <div className={cn(
        "fixed top-0 right-0 left-0 z-30 flex flex-col transition-all duration-200",
        sidebarCollapsed ? "md:left-16" : "md:left-[var(--sidebar-w)]"
      )}>
      {/* Health warning banner — solid bg so scrolled content doesn't bleed through */}
      {showBanner && healthWarnings.length > 0 && (
        <div className="bg-background border-b border-warning/30 px-4 py-1.5 flex items-center justify-center gap-3 relative before:absolute before:inset-0 before:bg-warning/10 before:pointer-events-none">
          <Shield className="w-3 h-3 text-warning-foreground shrink-0" />
          <span className="text-[11px] text-warning-foreground">
            {healthWarnings.length === 1
              ? `${healthWarnings[0].label}: ${healthWarnings[0].detail}`
              : `${healthWarnings.length} items need attention`}
          </span>
          {healthWarnings.length === 1 && healthWarnings[0].onClick === "ssl-setup" && (
            <button onClick={() => setShowSslModal(true)} className="text-[11px] text-primary hover:underline font-medium">Configure</button>
          )}
          {healthWarnings.length === 1 && healthWarnings[0].onClick === "setup-wizard" && (
            <button onClick={() => setShowWizard(true)} className="text-[11px] text-primary hover:underline font-medium">Fix now</button>
          )}
          {healthWarnings.length === 1 && !healthWarnings[0].onClick && healthWarnings[0].href && (
            <Link to={healthWarnings[0].href} className="text-[11px] text-primary hover:underline font-medium">Configure</Link>
          )}
          {healthWarnings.length > 1 && (
            <button onClick={() => setHealthOpen(true)} className="text-[11px] text-primary hover:underline font-medium">View</button>
          )}
          <button
            onClick={() => {
              setShowBanner(false);
              try { localStorage.setItem(BANNER_DISMISSED_KEY, bannerSigRef.current); } catch { /* storage blocked */ }
            }}
            className="text-warning-foreground hover:opacity-80 ml-1"
          >
            <X className="w-3 h-3" />
          </button>
        </div>
      )}
      <header className="h-[var(--topbar-h)] bg-background/80 backdrop-blur-xl border-b border-border flex items-center justify-between px-4 md:px-6">
        <div className="flex items-center gap-3">
          {/* Hamburger — mobile only */}
          <button
            onClick={onMenuClick}
            aria-label="Open menu"
            className="md:hidden h-9 w-9 rounded-md bg-secondary hover:bg-secondary/80 flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors shrink-0"
          >
            <Menu className="h-4 w-4" />
          </button>
          {/* Logo — mobile only (sidebar is hidden; show the N lettermark so the brand is visible) */}
          <NavLink to="/" className="md:hidden shrink-0">
            <SidebarLogo collapsed />
          </NavLink>
          {/* Page title — hidden on very small screens where it crowds the topbar */}
          <h1 className="font-display text-lg text-foreground hidden sm:block truncate">{title}</h1>

          {/* Share acts on the page you are on, so it sits by its title; only
              plugin pages can be shared, elsewhere it isn't shown. */}
          <div className="flex items-center shrink-0">
            <ShareButton />
          </div>
        </div>

        {/* Right actions */}
        <div className="flex items-center gap-3">
          {/* Notes on this page — hidden on phones */}
          <Tooltip label={noteCount > 0 ? `Notes on this page (${noteCount})` : "Notes on this page"} className="hidden sm:inline-flex">
            <button
              onClick={() => setNotesOpen(true)}
              aria-label={noteCount > 0 ? `Notes on this page, ${noteCount}` : "Notes on this page"}
              className={cn(buttonVariants({ variant: "secondary", size: "md" }), noteCount === 0 && "w-9 px-0")}
            >
              <MessageSquare className="h-4 w-4" />
              {noteCount > 0 && (
                <span className="text-xs font-mono-deck">{noteCount}</span>
              )}
            </button>
          </Tooltip>

          {/* Search */}
          <button
            onClick={() => setSearchOpen(true)}
            aria-label="Search"
            aria-keyshortcuts={IS_MAC ? "Meta+K" : "Control+K"}
            className={buttonVariants({ variant: "secondary", size: "md" })}
          >
            <Search className="h-4 w-4" />
            <span className="hidden sm:inline">Search</span>
            <kbd className="hidden sm:inline-flex h-5 items-center gap-0.5 rounded-md border border-border bg-background px-1.5 font-mono-deck text-[11px] text-muted-foreground">
              {IS_MAC ? <><span className="text-xs">⌘</span>K</> : "Ctrl K"}
            </kbd>
          </button>

          {/* Help: docs, API reference, Admin CLI, GitHub. Opens on click. */}
          <div className="relative" ref={helpRef}>
            <Tooltip label="Help & docs" hidden={helpOpen}>
              <button
                onClick={() => setHelpOpen((o) => !o)}
                aria-label="Help and documentation"
                aria-expanded={helpOpen}
                aria-controls="topbar-help-menu"
                className={cn(
                  "h-9 w-9 rounded-md flex items-center justify-center transition-colors",
                  onHelpPage || helpOpen
                    ? "bg-secondary text-foreground ring-1 ring-border"
                    : "bg-secondary text-muted-foreground hover:bg-secondary/80 hover:text-foreground",
                )}
              >
                <HelpCircle className="h-4 w-4" />
              </button>
            </Tooltip>
            {helpOpen && (
              <div id="topbar-help-menu" className="absolute right-0 top-11 z-50 w-60 bg-card border border-border rounded-lg shadow-xl overflow-hidden py-1">
                <HelpLink to="/docs" icon={BookOpen} label="Docs" hint="Guides and how-tos" active={path === "/docs" || (path.startsWith("/docs/") && !path.startsWith("/docs/api"))} />
                <HelpLink to="/docs/api" icon={Code} label="API reference" hint="Endpoints, with examples" active={path.startsWith("/docs/api")} />
                {hasPermission("admin.cli") && (
                  <HelpLink to="/admin/cli" icon={Terminal} label="Admin CLI" hint="Run admin commands" active={path.startsWith("/admin/cli")} />
                )}
                <div className="my-1 border-t border-border" />
                <a
                  href="https://github.com/nousviz/nousviz-app"
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => setHelpOpen(false)}
                  className="flex items-center gap-2.5 px-3 py-2 text-xs text-muted-foreground hover:text-foreground hover:bg-secondary/50 transition-colors"
                >
                  <Github className="w-3.5 h-3.5" />
                  NousViz on GitHub
                  <ExternalLink className="w-3 h-3 ml-auto opacity-60" />
                </a>
                <p className="px-3 pt-1.5 pb-1 text-[11px] text-muted-foreground font-mono-deck">NousViz v{healthData?.version ?? "—"}</p>
              </div>
            )}
          </div>

          {/* Health indicator */}
          {(() => {
            const checks = evaluateChecks(healthData, configData);
            const { level, label } = summarize(checks);
            const dotColor = level === "loading" ? "bg-muted-foreground animate-pulse" : level === "healthy" ? "bg-success" : level === "warning" ? "bg-warning" : "bg-danger";
            const textColor = level === "loading" ? "text-muted-foreground" : level === "healthy" ? "text-success-foreground" : level === "warning" ? "text-warning-foreground" : "text-danger-foreground";
            const CheckIcon = ({ status }: { status: string }) =>
              status === "pass" ? <CheckCircle2 className="w-3.5 h-3.5 text-success-foreground shrink-0" /> :
              status === "warn" ? <AlertTriangle className="w-3.5 h-3.5 text-warning-foreground shrink-0" /> :
              <XCircle className="w-3.5 h-3.5 text-danger-foreground shrink-0" />;

            return (
              <div className="relative" ref={healthRef}>
                <Tooltip label="System status" hidden={healthOpen}>
                <button
                  onClick={() => setHealthOpen(!healthOpen)}
                  aria-label={`System status: ${label}`}
                  aria-expanded={healthOpen}
                  className={cn("h-9 px-2.5 rounded-md bg-secondary hover:bg-secondary/80 flex items-center gap-2 text-xs transition-colors", textColor)}
                >
                  <span className={cn("w-2 h-2 rounded-full", dotColor)} />
                  <span className="hidden lg:inline font-medium">{healthData ? label : "Checking…"}</span>
                </button>
                </Tooltip>

                {healthOpen && (
                  <div className="absolute right-0 top-11 z-50 w-[320px] bg-card border border-border rounded-lg shadow-xl p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="font-display text-sm text-foreground">System Status</h3>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono-deck text-muted-foreground">NousViz v{healthData?.version ?? "—"}</span>
                        <Tooltip label="Check again" align="end">
                          <button
                            onClick={recheckHealth}
                            disabled={healthChecking || manualCheck}
                            aria-label="Check again"
                            className="h-6 w-6 rounded-md flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-secondary disabled:hover:bg-transparent transition-colors"
                          >
                            <RefreshCw className={cn("w-3.5 h-3.5", (healthChecking || manualCheck) && "animate-spin")} />
                          </button>
                        </Tooltip>
                      </div>
                    </div>

                    <div className="space-y-1">
                      {checks.map((check) => (
                        <div key={check.id} className="flex items-start gap-2.5 py-1.5">
                          <div className="pt-0.5 shrink-0"><CheckIcon status={check.status} /></div>
                          <div className="flex-1 min-w-0">
                            <div className="text-xs text-foreground truncate">{check.label}</div>
                            {check.detail && !check.action && (
                              <div className={cn(
                                "text-[11px] mt-0.5 break-words",
                                check.status === "pass" ? "text-success-foreground" : check.status === "warn" ? "text-warning-foreground" : "text-danger-foreground"
                              )}>
                                {check.detail}
                              </div>
                            )}
                            {check.detail && check.action && (
                              <div className="text-[11px] text-muted-foreground mt-0.5 break-words">{check.detail}</div>
                            )}
                          </div>
                          {check.action && (
                            <div className="shrink-0">
                              <CheckAction
                                action={check.action}
                                onFire={() => setHealthOpen(false)}
                                onSslSetup={() => setShowSslModal(true)}
                                onSetupWizard={() => setShowWizard(true)}
                              />
                            </div>
                          )}
                        </div>
                      ))}
                    </div>

                    <div className="border-t border-border pt-2 flex items-center justify-between">
                      <span className="text-[11px] text-muted-foreground">
                        {checks.filter(c => c.status === "pass").length} of {checks.length} checks passing
                      </span>
                      <Link
                        to="/system"
                        onClick={() => setHealthOpen(false)}
                        className="text-[11px] text-primary hover:underline"
                      >
                        Open System Status
                      </Link>
                      <span className="text-muted-foreground/30 mx-1">·</span>
                      <Link
                        to="/settings"
                        onClick={() => setHealthOpen(false)}
                        className="text-[11px] text-primary hover:underline"
                      >
                        Settings
                      </Link>
                    </div>
                  </div>
                )}
              </div>
            );
          })()}

          {/* User menu */}
          {currentUser && (
            <div className="relative" ref={userMenuRef}>
              <Tooltip label="Account" align="end" hidden={userMenuOpen}>
                <button
                  onClick={() => setUserMenuOpen(o => !o)}
                  aria-label={`Account menu for ${currentUser.name || currentUser.email}`}
                  aria-expanded={userMenuOpen}
                  className="h-9 w-9 rounded-md bg-secondary hover:bg-secondary/80 flex items-center justify-center transition-colors"
                >
                  <UserAvatar url={currentUser.avatar_url} name={currentUser.name} email={currentUser.email} size={24} />
                </button>
              </Tooltip>
              {userMenuOpen && (
                <div className="absolute right-0 top-11 z-50 w-56 bg-card border border-border rounded-lg shadow-xl overflow-hidden">
                  <div className="px-3 py-2.5 border-b border-border">
                    <p className="text-xs text-foreground font-medium truncate">{currentUser.name || currentUser.email}</p>
                    <p className="text-[11px] text-muted-foreground truncate">{currentUser.email}</p>
                    <span className={cn(
                      "inline-block mt-1 px-1.5 py-0.5 rounded-full border text-[11px]",
                      currentUser.role === "superadmin" ? "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-purple-500/30"
                      : currentUser.role === "admin" ? "bg-info/10 text-info-foreground border-info/30"
                      : currentUser.role === "analyst" ? "bg-success/10 text-success-foreground border-success/30"
                      : "bg-secondary text-muted-foreground border-border"
                    )}>{currentUser.role}</span>
                  </div>
                  <Link
                    to="/settings/profile"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2 text-xs text-muted-foreground hover:text-foreground hover:bg-secondary/50 transition-colors"
                  >
                    <User className="w-3.5 h-3.5" />
                    Profile
                  </Link>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs text-muted-foreground hover:text-danger-foreground hover:bg-secondary/50 transition-colors"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    Log out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </header>
      </div>

      {/* AI Chat */}
      {/* Notes panel */}
      <NotesPanel open={notesOpen} onClose={() => setNotesOpen(false)} />

      {/* Command palette */}
      <CommandPalette open={searchOpen} onClose={() => setSearchOpen(false)} onOpenNotes={openNotes} />
    </>
  );
}
